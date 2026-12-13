"""Authenticated JSON API for Loki events and PostgreSQL alert state."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from ipaddress import ip_address
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from starlette.concurrency import run_in_threadpool

from app.config import get_settings
from app.schemas.api import (
    AlertAcknowledgementRequest,
    AlertEventEvidence,
    AlertEvidenceResponse,
    AlertHistoryEntry,
    AlertLifecycleStatus,
    AlertPageResponse,
    AlertRecord,
    AlertStatusUpdateRequest,
    EventPageResponse,
    OspfEvidenceSummary,
    StorageHealthResponse,
    TelegramAlertNotifyResponse,
    TelegramDeliveryListResponse,
    TelegramDeliveryRecord,
    TelegramMuteCreateRequest,
    TelegramMuteDeleteResponse,
    TelegramMuteListResponse,
    TelegramMuteRecord,
    TelegramSettingsUpdate,
    TelegramStatusResponse,
    TelegramTestRequest,
)
from app.schemas.event import EventSeverity, EventType, EventVendor
from app.services.telegram_control import (
    TelegramChatNotAllowedError,
    TelegramControlService,
    TelegramNoAllowedChatsError,
)
from app.storage.base import (
    AlertQuery,
    AlertStateStorage,
    EventQuery,
    InvalidCursorError,
    LogStorage,
    StorageError,
    StorageUnavailableError,
)
from app.web.auth import require_api_csrf, require_api_user

AlertId = Annotated[
    str,
    Path(min_length=64, max_length=64, pattern=r"^[0-9a-f]{64}$"),
]


def create_api_router(
    logs: LogStorage,
    alerts: AlertStateStorage,
    telegram_control: TelegramControlService | None = None,
) -> APIRouter:
    router = APIRouter(prefix="/api/v1", tags=["storage-api"])
    tg_control = telegram_control or TelegramControlService(get_settings(), alerts)

    @router.get("/storage/health", response_model=StorageHealthResponse)
    async def storage_health(
        _user: Annotated[str, Depends(require_api_user)],
    ) -> StorageHealthResponse:
        loki_ready = await logs.ready()
        postgres_ready = await run_in_threadpool(alerts.ready)
        return StorageHealthResponse(
            status="ok" if loki_ready and postgres_ready else "degraded",
            loki="ready" if loki_ready else "unavailable",
            postgres="ready" if postgres_ready else "unavailable",
        )

    @router.get("/events", response_model=EventPageResponse)
    async def query_events(
        _user: Annotated[str, Depends(require_api_user)],
        start: Annotated[datetime | None, Query()] = None,
        end: Annotated[datetime | None, Query()] = None,
        severity: Annotated[EventSeverity | None, Query()] = None,
        event_type: Annotated[EventType | None, Query()] = None,
        vendor: Annotated[EventVendor | None, Query()] = None,
        device_name: Annotated[str | None, Query(min_length=1, max_length=255)] = None,
        interface_name: Annotated[str | None, Query(min_length=1, max_length=255)] = None,
        page_size: Annotated[int, Query(ge=1, le=500)] = 100,
        cursor: Annotated[str | None, Query(min_length=1, max_length=65536)] = None,
        include_ospf: Annotated[
            bool, Query(description="Include schema 1.1 OSPF events alongside legacy 1.0 events")
        ] = False,
    ) -> EventPageResponse:
        range_start, range_end = _time_range(start, end)
        try:
            page = await logs.query_events(
                EventQuery(
                    start=range_start,
                    end=range_end,
                    limit=page_size,
                    cursor=cursor,
                    severity=severity,
                    event_type=event_type,
                    vendor=vendor,
                    device_name=device_name,
                    interface_name=interface_name,
                    schema_version=None if include_ospf else "1.0",
                )
            )
        except InvalidCursorError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except StorageUnavailableError as exc:
            raise HTTPException(status_code=503, detail="Loki is unavailable") from exc
        except StorageError as exc:
            raise HTTPException(status_code=502, detail="Loki query failed") from exc
        return EventPageResponse(
            items=page.items,
            page_size=page_size,
            next_cursor=page.next_cursor,
        )

    @router.get("/alerts", response_model=AlertPageResponse)
    def query_alerts(
        _user: Annotated[str, Depends(require_api_user)],
        start: Annotated[datetime | None, Query()] = None,
        end: Annotated[datetime | None, Query()] = None,
        severity: Annotated[EventSeverity | None, Query()] = None,
        alert_status: Annotated[AlertLifecycleStatus | None, Query(alias="status")] = None,
        event_type: Annotated[EventType | None, Query()] = None,
        device_name: Annotated[str | None, Query(min_length=1, max_length=255)] = None,
        interface_name: Annotated[str | None, Query(min_length=1, max_length=255)] = None,
        page: Annotated[int, Query(ge=1)] = 1,
        page_size: Annotated[int, Query(ge=1, le=200)] = 50,
        rule_id: Annotated[str | None, Query(min_length=1, max_length=128)] = None,
        source_ip: Annotated[str | None, Query(min_length=1, max_length=64)] = None,
        search: Annotated[str | None, Query(min_length=1, max_length=200)] = None,
    ) -> AlertPageResponse:
        range_start, range_end = _time_range(start, end)
        try:
            address = (
                str(ip_address(ip_address(source_ip).packed)) if source_ip is not None else None
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail="Invalid source IP address") from exc
        try:
            result = alerts.query_alerts(
                AlertQuery(
                    start=range_start,
                    end=range_end,
                    page=page,
                    page_size=page_size,
                    severity=severity,
                    status=alert_status.value if alert_status else None,
                    event_type=event_type,
                    device_name=device_name,
                    interface_name=interface_name,
                    include_active_before_start=start is None and end is None,
                    rule_id=rule_id,
                    source_ip=address,
                    search=search,
                )
            )
        except StorageUnavailableError as exc:
            raise HTTPException(status_code=503, detail="PostgreSQL is unavailable") from exc
        except StorageError as exc:
            raise HTTPException(status_code=502, detail="Alert query failed") from exc
        return AlertPageResponse(
            items=result.items,
            total=result.total,
            page=page,
            page_size=page_size,
        )

    @router.get("/alerts/{alert_id}", response_model=AlertRecord)
    def get_alert(
        alert_id: AlertId,
        _user: Annotated[str, Depends(require_api_user)],
    ) -> AlertRecord:
        try:
            record = alerts.get_alert(alert_id)
        except StorageUnavailableError as exc:
            raise HTTPException(status_code=503, detail="PostgreSQL is unavailable") from exc
        except StorageError as exc:
            raise HTTPException(status_code=502, detail="Alert query failed") from exc
        if record is None:
            raise HTTPException(status_code=404, detail="Alert not found")
        return record

    @router.get("/alerts/{alert_id}/evidence", response_model=AlertEvidenceResponse)
    def get_alert_evidence(
        alert_id: AlertId,
        _user: Annotated[str, Depends(require_api_user)],
    ) -> AlertEvidenceResponse:
        try:
            result = alerts.get_alert_evidence(alert_id)
        except StorageUnavailableError as exc:
            raise HTTPException(status_code=503, detail="PostgreSQL is unavailable") from exc
        except StorageError as exc:
            raise HTTPException(status_code=502, detail="Alert evidence query failed") from exc
        if result is None:
            raise HTTPException(status_code=404, detail="Alert not found")
        return AlertEvidenceResponse(
            alert_id=alert_id,
            event_refs=tuple(AlertEventEvidence.model_validate(item) for item in result.event_refs),
            history=tuple(AlertHistoryEntry.model_validate(item) for item in result.history),
            ospf=OspfEvidenceSummary.model_validate(result.ospf) if result.ospf else None,
        )

    @router.post("/alerts/{alert_id}/acknowledge", response_model=AlertRecord)
    def acknowledge_alert(
        alert_id: AlertId,
        body: AlertAcknowledgementRequest,
        user: Annotated[str, Depends(require_api_user)],
        _csrf: Annotated[None, Depends(require_api_csrf)],
    ) -> AlertRecord:
        try:
            record = alerts.acknowledge(alert_id, user, body.note)
        except StorageUnavailableError as exc:
            raise HTTPException(status_code=503, detail="PostgreSQL is unavailable") from exc
        except StorageError as exc:
            raise HTTPException(status_code=502, detail="Alert acknowledgement failed") from exc
        if record is None:
            raise HTTPException(status_code=404, detail="Alert not found")
        return record

    @router.patch("/alerts/{alert_id}/status", response_model=AlertRecord)
    def update_alert_status(
        alert_id: AlertId,
        body: AlertStatusUpdateRequest,
        user: Annotated[str, Depends(require_api_user)],
        _csrf: Annotated[None, Depends(require_api_csrf)],
    ) -> AlertRecord:
        try:
            record = alerts.update_status(alert_id, body.status.value, user, body.note)
        except StorageUnavailableError as exc:
            raise HTTPException(status_code=503, detail="PostgreSQL is unavailable") from exc
        except StorageError as exc:
            raise HTTPException(status_code=502, detail="Alert status update failed") from exc
        if record is None:
            raise HTTPException(status_code=404, detail="Alert not found")
        return record

    @router.get("/telegram/status", response_model=TelegramStatusResponse, tags=["telegram-api"])
    def get_telegram_status(
        _user: Annotated[str, Depends(require_api_user)],
    ) -> TelegramStatusResponse:
        return tg_control.get_status()

    @router.patch(
        "/telegram/settings",
        response_model=TelegramStatusResponse,
        tags=["telegram-api"],
    )
    def update_telegram_settings(
        body: TelegramSettingsUpdate,
        user: Annotated[str, Depends(require_api_user)],
        _csrf: Annotated[None, Depends(require_api_csrf)],
    ) -> TelegramStatusResponse:
        try:
            return tg_control.update_settings(body, actor=user)
        except StorageUnavailableError as exc:
            raise HTTPException(status_code=503, detail="PostgreSQL is unavailable") from exc
        except StorageError as exc:
            raise HTTPException(status_code=502, detail="Telegram settings update failed") from exc

    @router.post("/telegram/test", response_model=TelegramDeliveryRecord, tags=["telegram-api"])
    async def send_telegram_test(
        body: TelegramTestRequest,
        user: Annotated[str, Depends(require_api_user)],
        _csrf: Annotated[None, Depends(require_api_csrf)],
    ) -> TelegramDeliveryRecord:
        try:
            return await tg_control.send_test(body, actor=user)
        except TelegramChatNotAllowedError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except TelegramNoAllowedChatsError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.post(
        "/telegram/alerts/{alert_id}/notify",
        response_model=TelegramAlertNotifyResponse,
        tags=["telegram-api"],
    )
    async def notify_telegram_alert(
        alert_id: AlertId,
        user: Annotated[str, Depends(require_api_user)],
        _csrf: Annotated[None, Depends(require_api_csrf)],
    ) -> TelegramAlertNotifyResponse:
        try:
            result = await tg_control.notify_alert(alert_id, actor=user)
        except StorageUnavailableError as exc:
            raise HTTPException(status_code=503, detail="PostgreSQL is unavailable") from exc
        except StorageError as exc:
            raise HTTPException(status_code=502, detail="Telegram alert notify failed") from exc
        if result is None:
            raise HTTPException(status_code=404, detail="Alert not found")
        return result

    @router.get("/telegram/mutes", response_model=TelegramMuteListResponse, tags=["telegram-api"])
    def list_telegram_mutes(
        _user: Annotated[str, Depends(require_api_user)],
        active_only: Annotated[bool, Query()] = True,
    ) -> TelegramMuteListResponse:
        try:
            return tg_control.list_mutes(active_only=active_only)
        except StorageUnavailableError as exc:
            raise HTTPException(status_code=503, detail="PostgreSQL is unavailable") from exc
        except StorageError as exc:
            raise HTTPException(status_code=502, detail="Telegram mute query failed") from exc

    @router.post(
        "/telegram/mutes",
        response_model=TelegramMuteRecord,
        status_code=status.HTTP_201_CREATED,
        tags=["telegram-api"],
    )
    def create_telegram_mute(
        body: TelegramMuteCreateRequest,
        user: Annotated[str, Depends(require_api_user)],
        _csrf: Annotated[None, Depends(require_api_csrf)],
    ) -> TelegramMuteRecord:
        try:
            return tg_control.create_mute(body, actor=user)
        except StorageUnavailableError as exc:
            raise HTTPException(status_code=503, detail="PostgreSQL is unavailable") from exc
        except StorageError as exc:
            raise HTTPException(status_code=502, detail="Telegram mute creation failed") from exc

    @router.delete(
        "/telegram/mutes/{mute_id}",
        response_model=TelegramMuteDeleteResponse,
        tags=["telegram-api"],
    )
    def delete_telegram_mute(
        mute_id: Annotated[int, Path(ge=1)],
        _user: Annotated[str, Depends(require_api_user)],
        _csrf: Annotated[None, Depends(require_api_csrf)],
    ) -> TelegramMuteDeleteResponse:
        try:
            result = tg_control.delete_mute(mute_id)
        except StorageUnavailableError as exc:
            raise HTTPException(status_code=503, detail="PostgreSQL is unavailable") from exc
        except StorageError as exc:
            raise HTTPException(status_code=502, detail="Telegram mute deletion failed") from exc
        if result is None:
            raise HTTPException(status_code=404, detail="Telegram mute not found")
        return result

    @router.get(
        "/telegram/deliveries",
        response_model=TelegramDeliveryListResponse,
        tags=["telegram-api"],
    )
    def list_telegram_deliveries(
        _user: Annotated[str, Depends(require_api_user)],
        limit: Annotated[int, Query(ge=1, le=500)] = 50,
        delivery_status: Annotated[str | None, Query(alias="status", max_length=64)] = None,
        alert_id: Annotated[str | None, Query(max_length=64)] = None,
    ) -> TelegramDeliveryListResponse:
        try:
            return tg_control.list_deliveries(
                limit=limit,
                status=delivery_status,
                alert_id=alert_id,
            )
        except StorageUnavailableError as exc:
            raise HTTPException(status_code=503, detail="PostgreSQL is unavailable") from exc
        except StorageError as exc:
            raise HTTPException(status_code=502, detail="Telegram delivery query failed") from exc

    return router


def _time_range(start: datetime | None, end: datetime | None) -> tuple[datetime, datetime]:
    range_end = end or datetime.now(UTC)
    range_start = start or range_end - timedelta(hours=24)
    if any(value.tzinfo is None or value.utcoffset() is None for value in (range_start, range_end)):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="start and end must include a timezone",
        )
    range_start = range_start.astimezone(UTC)
    range_end = range_end.astimezone(UTC)
    if range_start >= range_end:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="start must be earlier than end",
        )
    return range_start, range_end
