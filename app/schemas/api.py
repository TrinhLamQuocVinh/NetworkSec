"""Versioned JSON contracts for the Phase 5 backend API."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from ipaddress import IPv4Address
from typing import Annotated, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictInt,
    StrictStr,
    field_validator,
)

from app.schemas.correlation import OspfAdjacencyKey, OspfReporterState
from app.schemas.event import EventSeverity, EventType, NormalizedEvent


class AlertLifecycleStatus(StrEnum):
    NEW = "new"
    ACKNOWLEDGED = "acknowledged"
    RESOLVED = "resolved"


class AlertRecord(BaseModel):
    """Aggregated alert state returned by PostgreSQL."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal["1.0"] = "1.0"
    aggregate_id: Annotated[StrictStr, Field(min_length=64, max_length=64)]
    rule_id: Annotated[StrictStr, Field(min_length=1, max_length=128)]
    event_family: Annotated[StrictStr, Field(min_length=1, max_length=64)]
    device_name: StrictStr | None = None
    interface_name: StrictStr | None = None
    event_types: tuple[EventType, ...]
    window_start: AwareDatetime
    window_end: AwareDatetime
    count: Annotated[StrictInt, Field(ge=1)]
    first_seen: AwareDatetime
    last_seen: AwareDatetime
    severity: EventSeverity
    status: AlertLifecycleStatus
    acknowledged_by: StrictStr | None = None
    acknowledged_at: AwareDatetime | None = None
    status_changed_by: StrictStr | None = None
    status_changed_at: AwareDatetime
    note: StrictStr | None = None
    created_at: AwareDatetime
    updated_at: AwareDatetime


class EventPageResponse(BaseModel):
    schema_version: Literal["1.0"] = "1.0"
    items: tuple[NormalizedEvent, ...]
    page_size: StrictInt
    next_cursor: StrictStr | None = None


class AlertPageResponse(BaseModel):
    schema_version: Literal["1.0"] = "1.0"
    items: tuple[AlertRecord, ...]
    page: StrictInt
    page_size: StrictInt
    total: StrictInt


class AlertEventEvidence(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    event_id: StrictStr
    timestamp: AwareDatetime
    event_type: EventType | None
    reporter_router_id: IPv4Address | None
    is_current: bool
    source_ip: StrictStr | None


class AlertHistoryEntry(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    previous_status: AlertLifecycleStatus | None
    status: AlertLifecycleStatus
    source: StrictStr
    actor: StrictStr | None
    note: StrictStr | None
    changed_at: AwareDatetime


class OspfEvidenceSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    adjacency: OspfAdjacencyKey
    technical_recovered_at: AwareDatetime | None
    superseded_at: AwareDatetime | None
    reporters: tuple[OspfReporterState, ...]


class AlertEvidenceResponse(BaseModel):
    schema_version: Literal["1.0"] = "1.0"
    alert_id: StrictStr
    event_refs: tuple[AlertEventEvidence, ...]
    history: tuple[AlertHistoryEntry, ...]
    ospf: OspfEvidenceSummary | None


AlertNote = Annotated[StrictStr, Field(min_length=1, max_length=1000, pattern=r"^[^\x00]+$")]


class AlertAcknowledgementRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    note: AlertNote | None = None


class AlertStatusUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: AlertLifecycleStatus
    note: AlertNote | None = None


class StorageHealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    loki: Literal["ready", "unavailable"]
    postgres: Literal["ready", "unavailable"]
    checked_at: AwareDatetime = Field(default_factory=lambda: datetime.now(UTC))


_FALLBACK_TIMEZONES = frozenset({"UTC", "Asia/Ho_Chi_Minh", "Asia/Bangkok"})


def _validate_timezone_name(value: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("timezone must not be empty")
    if cleaned in _FALLBACK_TIMEZONES:
        return cleaned
    try:
        ZoneInfo(cleaned)
    except ZoneInfoNotFoundError as exc:
        raise ValueError("Invalid timezone") from exc
    return cleaned


class TelegramStatusStats(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sent_24h: Annotated[StrictInt, Field(ge=0)] = 0
    failed_24h: Annotated[StrictInt, Field(ge=0)] = 0
    active_mutes: Annotated[StrictInt, Field(ge=0)] = 0


class TelegramStatusResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: StrictBool
    mode: Literal["live", "paused", "unconfigured"]
    configured: StrictBool
    bot_username: StrictStr | None = None
    allowed_chat_count: Annotated[StrictInt, Field(ge=0)]
    allowed_chat_ids_masked: tuple[StrictStr, ...]
    min_severity: EventSeverity
    rate_limit: Annotated[StrictInt, Field(ge=1, le=1000)]
    rate_window_seconds: Annotated[StrictInt, Field(ge=1, le=3600)]
    timezone: StrictStr
    poll_active: StrictBool
    last_delivery_at: AwareDatetime | None = None
    last_error: StrictStr | None = None
    stats: TelegramStatusStats


class TelegramSettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: StrictBool | None = None
    min_severity: EventSeverity | None = None
    rate_limit: Annotated[StrictInt, Field(ge=1, le=1000)] | None = None
    rate_window_seconds: Annotated[StrictInt, Field(ge=1, le=3600)] | None = None
    timezone: Annotated[StrictStr, Field(min_length=1, max_length=64)] | None = None

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _validate_timezone_name(value)


class TelegramTestRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    chat_id: StrictInt | StrictStr | None = None
    message: Annotated[StrictStr, Field(min_length=1, max_length=1000)] | None = None

    @field_validator("chat_id")
    @classmethod
    def validate_chat_id(cls, value: int | str | None) -> int | None:
        if value is None:
            return None
        if isinstance(value, int):
            return value
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("chat_id must not be empty")
        try:
            return int(cleaned)
        except ValueError as exc:
            raise ValueError("chat_id must be an integer") from exc


class TelegramDeliveryRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: Annotated[StrictInt, Field(ge=0)]
    alert_id: StrictStr | None = None
    chat_id_masked: StrictStr
    direction: StrictStr
    action: StrictStr
    status: StrictStr
    mode: StrictStr | None = None
    message_id: StrictInt | None = None
    error: StrictStr | None = None
    created_at: AwareDatetime


class TelegramAlertNotifyResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    alert_id: StrictStr
    deliveries: tuple[TelegramDeliveryRecord, ...]


class TelegramMuteCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rule_key: Annotated[StrictStr, Field(min_length=1, max_length=128)]
    duration_minutes: Annotated[StrictInt, Field(ge=1, le=10080)]
    reason: Annotated[StrictStr, Field(min_length=1, max_length=500)] | None = None
    target: Annotated[StrictStr, Field(min_length=1, max_length=255)] | None = None

    @field_validator("rule_key")
    @classmethod
    def validate_rule_key(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("rule_key must not be empty")
        return cleaned


class TelegramMuteRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: StrictInt
    rule_key: StrictStr
    scope: Literal["rule", "target"]
    target: StrictStr | None = None
    reason: StrictStr | None = None
    muted_by: StrictStr
    muted_until: AwareDatetime
    created_at: AwareDatetime


class TelegramMuteListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: tuple[TelegramMuteRecord, ...]


class TelegramMuteDeleteResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    deleted: StrictBool
    id: StrictInt


class TelegramDeliveryListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: tuple[TelegramDeliveryRecord, ...]
    total: Annotated[StrictInt, Field(ge=0)]


class ErrorResponse(BaseModel):
    detail: str


class ValidationIssue(BaseModel):
    loc: list[str | int]
    type: str
    msg: str


class ValidationErrorResponse(BaseModel):
    detail: str | list[ValidationIssue]
