"""Explicit disabled backend used when PostgreSQL is not configured."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from app.schemas.api import AlertRecord
from app.schemas.correlation import AggregatedAlert, OspfCorrelationSnapshot
from app.schemas.event import EventSeverity, NormalizedEvent
from app.storage.base import (
    AlertEvidence,
    AlertPage,
    AlertQuery,
    AlertQueueSummary,
    StorageUnavailableError,
    TelegramDeliveryLog,
    TelegramDeliveryStats,
    TelegramRuleMute,
    TelegramSettingsRecord,
    TelegramSyncOutboxItem,
)


class UnavailableAlertStorage:
    def migrate(self) -> None:
        return None

    def upsert_alert(self, alert: AggregatedAlert, event: NormalizedEvent) -> AlertRecord:
        raise StorageUnavailableError("PostgreSQL is not configured")

    def apply_ospf_snapshot(self, snapshot: OspfCorrelationSnapshot) -> bool:
        raise StorageUnavailableError("PostgreSQL is not configured")

    def query_alerts(self, query: AlertQuery) -> AlertPage:
        raise StorageUnavailableError("PostgreSQL is not configured")

    def get_alert(self, aggregate_id: str) -> AlertRecord | None:
        raise StorageUnavailableError("PostgreSQL is not configured")

    def get_alert_evidence(self, aggregate_id: str) -> AlertEvidence | None:
        raise StorageUnavailableError("PostgreSQL is not configured")

    def queue_summary(self, start: datetime, end: datetime) -> AlertQueueSummary:
        raise StorageUnavailableError("PostgreSQL is not configured")

    def acknowledge(self, aggregate_id: str, actor: str, note: str | None) -> AlertRecord | None:
        raise StorageUnavailableError("PostgreSQL is not configured")

    def update_status(
        self, aggregate_id: str, status: str, actor: str, note: str | None
    ) -> AlertRecord | None:
        raise StorageUnavailableError("PostgreSQL is not configured")

    def dashboard_stats(self, start: datetime, end: datetime) -> dict[str, Any]:
        raise StorageUnavailableError("PostgreSQL is not configured")

    def claim_notifications(
        self, minimum_severity: EventSeverity, now: datetime, limit: int = 100
    ) -> tuple[AlertRecord, ...]:
        raise StorageUnavailableError("PostgreSQL is not configured")

    def get_telegram_message_id(self, aggregate_id: str, chat_id: int) -> int | None:
        raise StorageUnavailableError("PostgreSQL is not configured")

    def save_telegram_message_id(self, aggregate_id: str, chat_id: int, message_id: int) -> None:
        raise StorageUnavailableError("PostgreSQL is not configured")

    def get_telegram_settings(self) -> TelegramSettingsRecord:
        raise StorageUnavailableError("PostgreSQL is not configured")

    def update_telegram_settings(
        self,
        enabled: bool | None = None,
        min_severity: EventSeverity | str | None = None,
        rate_limit: int | None = None,
        rate_window_seconds: int | None = None,
        timezone: str | None = None,
        updated_by: str | None = None,
    ) -> TelegramSettingsRecord:
        raise StorageUnavailableError("PostgreSQL is not configured")

    def list_telegram_mutes(
        self, active_only: bool = True, now: datetime | None = None
    ) -> tuple[TelegramRuleMute, ...]:
        raise StorageUnavailableError("PostgreSQL is not configured")

    def create_telegram_mute(
        self,
        rule_key: str,
        muted_by: str,
        muted_until: datetime,
        target: str | None = None,
        reason: str | None = None,
    ) -> TelegramRuleMute:
        raise StorageUnavailableError("PostgreSQL is not configured")

    def delete_telegram_mute(self, mute_id: int) -> bool:
        raise StorageUnavailableError("PostgreSQL is not configured")

    def is_rule_muted(self, rule_key: str, now: datetime | None = None) -> bool:
        raise StorageUnavailableError("PostgreSQL is not configured")

    def record_telegram_delivery(
        self,
        chat_id: str | int,
        status: str,
        alert_id: str | None = None,
        direction: str = "outbound",
        action: str = "notify",
        message_id: int | None = None,
        error: str | None = None,
        created_at: datetime | None = None,
    ) -> TelegramDeliveryLog:
        raise StorageUnavailableError("PostgreSQL is not configured")

    def list_telegram_deliveries(
        self,
        limit: int = 50,
        status: str | None = None,
        alert_id: str | None = None,
    ) -> tuple[TelegramDeliveryLog, ...]:
        raise StorageUnavailableError("PostgreSQL is not configured")

    def get_telegram_delivery_stats(self, since: datetime | None = None) -> TelegramDeliveryStats:
        raise StorageUnavailableError("PostgreSQL is not configured")

    def claim_telegram_sync_outbox(self, limit: int = 20) -> tuple[TelegramSyncOutboxItem, ...]:
        raise StorageUnavailableError("PostgreSQL is not configured")

    def mark_telegram_sync_processed(self, outbox_id: int, error: str | None = None) -> None:
        raise StorageUnavailableError("PostgreSQL is not configured")

    def resolve_aggregate_id_prefix(self, prefix: str) -> str | None:
        raise StorageUnavailableError("PostgreSQL is not configured")

    def acknowledge_from_telegram(
        self, aggregate_id: str, actor: str, note: str | None = None
    ) -> AlertRecord | None:
        raise StorageUnavailableError("PostgreSQL is not configured")

    def ready(self) -> bool:
        return False
