"""Health command tests without starting external storage services."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import AsyncMock, Mock

import pytest

from app.processor.__main__ import _wait_for_storage
from app.processor.healthcheck import main
from app.processor.state import ProcessorStateStore


def test_healthcheck_requires_fresh_healthy_state(tmp_path: Path, monkeypatch) -> None:
    path = tmp_path / "state.db"
    monkeypatch.setenv("PROCESSOR_STATE_PATH", str(path))
    monkeypatch.setenv("PROCESSOR_HEALTH_MAX_AGE_SECONDS", "30")

    assert main() == 1
    state = ProcessorStateStore(path)
    state.initialize()
    assert main() == 1

    state.heartbeat()
    assert main() == 0

    stale = (datetime.now(UTC) - timedelta(seconds=60)).isoformat()
    with state.connect() as connection:
        connection.execute("UPDATE processor_health SET heartbeat_at = ?", (stale,))
    assert main() == 1
    state.heartbeat()
    assert main() == 0

    state.mark_blocked("test failure")
    state.heartbeat()
    assert main() == 1


@pytest.mark.asyncio
async def test_processor_waits_for_loki_runtime_readiness() -> None:
    logs = Mock(ready=AsyncMock(side_effect=[False, True]))
    alerts = Mock(ready=Mock(return_value=True))

    await _wait_for_storage(logs, alerts)

    assert logs.ready.await_count == 2
    alerts.ready.assert_called_once_with()


@pytest.mark.asyncio
async def test_processor_startup_has_a_bounded_storage_wait() -> None:
    logs = Mock(ready=AsyncMock(return_value=False))
    alerts = Mock(ready=Mock(return_value=True))

    with pytest.raises(RuntimeError, match="storage dependencies are not ready"):
        await _wait_for_storage(logs, alerts, timeout_seconds=0.01)

    alerts.ready.assert_not_called()
