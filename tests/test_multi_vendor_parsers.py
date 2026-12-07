from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.parsers import parse_syslog
from app.schemas.event import (
    MAX_RAW_MESSAGE_BYTES,
    EventOutcome,
    EventSeverity,
    EventType,
    EventVendor,
    NormalizedEvent,
    ParseStatus,
)

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "fixtures" / "logs"
RECEIVED_AT = datetime(2026, 10, 26, 13, 0, tzinfo=UTC)


def fixture_lines(name: str) -> list[str]:
    return (FIXTURES / name).read_text(encoding="utf-8").splitlines()


def parsed(raw_message: str, *, source_host: str | None = None) -> NormalizedEvent:
    result = parse_syslog(
        raw_message,
        received_at=RECEIVED_AT,
        source_host=source_host,
    )
    assert result.status is ParseStatus.PARSED, result
    assert result.event is not None
    assert result.event.raw_message == raw_message
    return result.event


def test_cisco_link_down_fixture() -> None:
    raw_message = fixture_lines("cisco-ios.log")[2]
    event = parsed(raw_message, source_host="core-switch-01")

    assert event.schema_version == "1.0"
    assert event.vendor is EventVendor.CISCO
    assert event.product == "IOS"
    assert event.event_type is EventType.LINK_DOWN
    assert event.severity is EventSeverity.HIGH
    assert event.outcome is EventOutcome.FAILURE
    assert event.device_name == "core-switch-01"
    assert event.interface_name == "GigabitEthernet0/2"
    assert event.interface_state == "down"
    assert event.rule_id == "LINK-3-UPDOWN"
    assert event.timestamp == datetime(2026, 10, 26, 12, 5, 41, 29_000, tzinfo=UTC)


def test_cisco_configuration_change_fixture() -> None:
    event = parsed(fixture_lines("cisco-ios.log")[1], source_host="core-switch-01")

    assert event.event_type is EventType.CONFIGURATION_CHANGE
    assert event.username == "netadmin"
    assert event.session == "vty0"
    assert str(event.source_ip) == "10.0.99.10"
    assert event.action == "configured"
    assert event.rule_id == "SYS-5-CONFIG_I"


def test_cisco_port_security_fixture() -> None:
    event = parsed(fixture_lines("cisco-ios.log")[3], source_host="access-switch-01")

    assert event.event_type is EventType.PORT_SECURITY
    assert event.severity is EventSeverity.CRITICAL
    assert event.outcome is EventOutcome.DENIED
    assert event.interface_name == "GigabitEthernet0/4"
    assert event.mac_address == "0050.56aa.bbcc"
    assert event.rule_id == "PORT_SECURITY-2-PSECURE_VIOLATION"


@pytest.mark.parametrize(
    ("line_number", "source_ip", "method", "severity"),
    [
        (0, "198.51.100.23", "ssh", EventSeverity.CRITICAL),
        (1, "198.51.100.31", "winbox", EventSeverity.MEDIUM),
    ],
)
def test_mikrotik_login_failure_fixtures(
    line_number: int,
    source_ip: str,
    method: str,
    severity: EventSeverity,
) -> None:
    event = parsed(fixture_lines("mikrotik.log")[line_number], source_host="edge-router-01")

    assert event.vendor is EventVendor.MIKROTIK
    assert event.product == "RouterOS"
    assert event.event_type is EventType.LOGIN_FAILURE
    assert event.outcome is EventOutcome.FAILURE
    assert event.username == "admin"
    assert str(event.source_ip) == source_ip
    assert event.auth_method == method
    assert event.severity is severity
    assert event.timestamp == datetime(
        2026, 10, 26, 12, 1 if line_number == 0 else 3, 7 if line_number == 0 else 5, tzinfo=UTC
    )


@pytest.mark.parametrize("line_number", [0, 2])
def test_pfsense_acl_deny_fixtures(line_number: int) -> None:
    raw_message = fixture_lines("pfsense-opnsense.log")[line_number]
    event = parsed(raw_message)

    expected = {
        0: ("203.0.113.45", "10.0.10.20", 51514, 22, "1000000103"),
        2: ("203.0.113.99", "10.0.20.10", 42420, 443, "1000000105"),
    }[line_number]
    assert event.vendor is EventVendor.PFSENSE
    assert event.product == "pfSense"
    assert event.event_type is EventType.ACL_DENY
    assert event.outcome is EventOutcome.DENIED
    assert event.action == "block"
    assert event.direction == "in"
    assert event.interface_name == "em0"
    assert event.protocol == "tcp"
    assert str(event.source_ip) == expected[0]
    assert str(event.destination_ip) == expected[1]
    assert event.source_port == expected[2]
    assert event.destination_port == expected[3]
    assert event.rule_id == expected[4]
    assert event.rule_tracker == "1000000004"


def test_pfsense_272_hostless_icmp_block_fixture() -> None:
    raw_message = fixture_lines("pfsense-opnsense.log")[4]
    event = parsed(raw_message, source_host="10.10.254.2")

    assert event.vendor is EventVendor.PFSENSE
    assert event.product == "pfSense"
    assert event.event_type is EventType.ACL_DENY
    assert event.outcome is EventOutcome.DENIED
    assert event.device_name == "10.10.254.2"
    assert event.interface_name == "em1.20"
    assert event.protocol == "icmp"
    assert str(event.source_ip) == "10.10.20.10"
    assert str(event.destination_ip) == "10.10.10.10"
    assert event.source_port is None
    assert event.destination_port is None
    assert event.rule_id == "88"
    assert event.rule_tracker == "1795888569"


def test_pfsense_272_hostless_tcp_block_fixture() -> None:
    raw_message = fixture_lines("pfsense-opnsense.log")[5]
    event = parsed(raw_message, source_host="10.10.254.2")

    assert event.vendor is EventVendor.PFSENSE
    assert event.product == "pfSense"
    assert event.event_type is EventType.ACL_DENY
    assert event.outcome is EventOutcome.DENIED
    assert event.device_name == "10.10.254.2"
    assert event.interface_name == "em1.20"
    assert event.protocol == "tcp"
    assert str(event.source_ip) == "10.10.20.10"
    assert str(event.destination_ip) == "10.10.20.1"
    assert event.source_port == 39814
    assert event.destination_port == 443
    assert event.rule_id == "87"
    assert event.rule_tracker == "1795888505"


def test_pfsense_hostless_udp_and_missing_source_host() -> None:
    udp_line = (
        "Dec  1 12:22:57 filterlog[75802]: 89,,,1795888600,em1.20,match,block,in,"
        "4,0x0,,64,60097,0,DF,17,udp,60,10.10.20.10,10.10.10.10,5353,53,40"
    )
    event = parsed(udp_line, source_host="10.10.254.2")
    assert event.device_name == "10.10.254.2"
    assert event.protocol == "udp"
    assert event.source_port == 5353
    assert event.destination_port == 53

    without_host = parsed(udp_line, source_host=None)
    assert without_host.device_name is None


@pytest.mark.parametrize(
    ("raw_message", "source_host", "expected_reason"),
    [
        (
            "Oct 26 12:00:01 edge-opnsense filterlog[1847]: "
            "1000000103,,,1000000004,em0,match,block,in,4,0x0,,64,48723,0,none,"
            "6,tcp,60,203.0.113.45,10.0.10.20,51514,22,0,S,2654407311,,64240,,mss",
            None,
            "unsupported_firewall_vendor",
        ),
        (
            "Dec  1 12:22:49 filterlog[75802]: 88,,,1795888569,em1.20,match,block,in,"
            "4,0x0,,64,58783,0,DF,1,icmp,84,10.10.20.10,10.10.10.10,request,44314,164",
            "edge-opnsense",
            "unsupported_firewall_vendor",
        ),
        (
            "Dec  1 12:22:49 filterlog[75802]: 88,,,1795888569,em1.20,match,block,in,"
            "4,0x0,,64,58783,0,DF,47,gre,84,10.10.20.10,10.10.10.10",
            "10.10.254.2",
            "unsupported_filterlog_protocol",
        ),
    ],
)
def test_pfsense_unsupported_vendor_and_protocol_return_unknown(
    raw_message: str,
    source_host: str | None,
    expected_reason: str,
) -> None:
    result = parse_syslog(raw_message, received_at=RECEIVED_AT, source_host=source_host)
    assert result.status is ParseStatus.UNKNOWN
    assert result.event is None
    assert result.reason == expected_reason


@pytest.mark.parametrize(
    "raw_message",
    [
        fixture_lines("cisco-ios.log")[0],
        fixture_lines("cisco-ios.log")[4],
        fixture_lines("pfsense-opnsense.log")[1],
        fixture_lines("pfsense-opnsense.log")[3],
        fixture_lines("openvswitch.log")[0],
    ],
)
def test_known_but_unsupported_fixture_is_safe(raw_message: str) -> None:
    result = parse_syslog(raw_message, received_at=RECEIVED_AT)

    assert result.status is ParseStatus.UNKNOWN
    assert result.event is None
    assert result.raw_message == raw_message


@pytest.mark.parametrize(
    ("raw_message", "reason"),
    [
        ("", "empty_message"),
        ("bad\nsecond record", "invalid_record_delimiter"),
        ("Oct 26 12:05:41.029: %LINK-3-UPDOWN: Interface", "invalid_link_state"),
        (
            "oct/26/2026 12:01:07 system,error login failure for user admin from not-an-ip via ssh",
            "parser_validation_failed",
        ),
        (
            "Oct 26 12:00:01 edge-pfsense filterlog[1847]: 1,2,3",
            "short_filterlog_record",
        ),
        (
            "edge-pfsense filterlog[1847]: 1000000103,,,1000000004,em0,match,block,in,"
            "4,0x0,,64,48723,0,none,6,tcp,60,203.0.113.45,10.0.10.20,51514,22",
            "invalid_filterlog_header",
        ),
        (
            "Dec  1 12:22:57 filterlog[75802]: 87,,,1795888505,em1.20,match,block,in,"
            "4,0x0,,64,60097,0,DF,6,tcp,60,10.10.20.10,10.10.20.1,39814",
            "missing_filterlog_ports",
        ),
        (
            "Dec  1 12:22:49 filterlog[75802]: 88,,,1795888569,em1.20,match,block,in,"
            "4,0x0,,64,58783,0,DF,1,icmp,84,10.10.20.10,10.10.10.10,",
            "missing_filterlog_icmp_data",
        ),
        (
            "abc/26/2026 12:01:07 system,error login failure for user admin from 192.0.2.1 via ssh",
            "parser_validation_failed",
        ),
        ("invalid-surrogate-\ud800", "invalid_unicode"),
    ],
)
def test_malformed_records_return_diagnostics(raw_message: str, reason: str) -> None:
    result = parse_syslog(raw_message, received_at=RECEIVED_AT)

    assert result.status is ParseStatus.MALFORMED
    assert result.event is None
    assert result.raw_message == raw_message
    assert result.reason == reason


def test_oversized_record_is_rejected_before_regex_matching() -> None:
    raw_message = "x" * (MAX_RAW_MESSAGE_BYTES + 1)
    result = parse_syslog(raw_message, received_at=RECEIVED_AT)

    assert result.status is ParseStatus.MALFORMED
    assert result.reason == "message_too_large"
    assert result.raw_message is raw_message


def test_event_identity_is_stable_across_replay_receipt_time() -> None:
    raw_message = fixture_lines("cisco-ios.log")[2]
    first = parse_syslog(raw_message, received_at=RECEIVED_AT, source_host="switch-01")
    replay = parse_syslog(
        raw_message,
        received_at=datetime(2026, 10, 27, 13, 0, tzinfo=UTC),
        source_host="switch-01",
    )

    assert first.event is not None and replay.event is not None
    assert first.event.event_id == replay.event.event_id


def test_event_schema_forbids_unknown_fields() -> None:
    event = parsed(fixture_lines("mikrotik.log")[0], source_host="router-01")
    payload = event.model_dump()
    payload["unexpected"] = "not allowed"

    with pytest.raises(ValidationError):
        NormalizedEvent.model_validate(payload)


def test_event_json_schema_exposes_supported_contract_versions() -> None:
    schema = NormalizedEvent.model_json_schema()

    assert schema["properties"]["schema_version"]["enum"] == ["1.0", "1.1"]
    assert schema["properties"]["schema_version"]["default"] == "1.0"
    assert schema["properties"]["parser_version"]["const"] == "1.0"


def test_legacy_event_wire_fields_and_identity_are_unchanged() -> None:
    raw = fixture_lines("cisco-ios.log")[2]
    event = parsed(raw, source_host="R2")
    old_identity = "\x1f".join(
        ("1.0", "cisco", "cisco_ios", "R2", event.timestamp.isoformat(), raw)
    )
    payload = event.model_dump(mode="json")

    assert event.event_id == hashlib.sha256(old_identity.encode()).hexdigest()
    assert set(payload) == {
        "schema_version",
        "event_id",
        "timestamp",
        "received_at",
        "vendor",
        "product",
        "event_type",
        "severity",
        "outcome",
        "device_name",
        "message",
        "raw_message",
        "rule_id",
        "rule_tracker",
        "interface_name",
        "interface_state",
        "source_ip",
        "destination_ip",
        "source_port",
        "destination_port",
        "protocol",
        "direction",
        "action",
        "username",
        "auth_method",
        "session",
        "mac_address",
        "vendor_severity",
        "parser_name",
        "parser_version",
    }
    assert payload["schema_version"] == "1.0"
    assert payload["rule_tracker"] is None
    assert NormalizedEvent.model_validate(payload) == event
    assert (
        NormalizedEvent.model_validate(
            payload | {"event_type": "routing_neighbor_down"}
        ).schema_version
        == "1.0"
    )
    for fields in ({"current_state": None}, {"event_type": "routing_neighbor_up"}):
        with pytest.raises(ValidationError):
            NormalizedEvent.model_validate(payload | fields)
