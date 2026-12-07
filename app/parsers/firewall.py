"""Parser for verified pfSense IPv4 filterlog block records."""

from __future__ import annotations

import csv
import re
from datetime import datetime, tzinfo

from app.parsers.base import ParserAttempt, parse_timestamp_without_year
from app.schemas.event import (
    EventOutcome,
    EventSeverity,
    EventType,
    EventVendor,
    NormalizedEvent,
)

PARSER_NAME = "pfsense_filterlog"
HEADER = re.compile(
    r"^(?P<month>[A-Z][a-z]{2})\s+(?P<day>\d{1,2})\s+"
    r"(?P<clock>\d{2}:\d{2}:\d{2})\s+"
    r"(?:(?P<hostname>[^\s]+)\s+)?"
    r"filterlog\[(?P<pid>\d+)\]: (?P<payload>.+)$"
)


def _port(value: str) -> int | None:
    return int(value) if value else None


def parse_firewall(
    raw_message: str,
    *,
    received_at: datetime,
    source_timezone: tzinfo,
    source_host: str | None,
) -> ParserAttempt:
    """Parse pfSense IPv4 block records using the documented CSV field order."""
    if " filterlog[" not in raw_message:
        return ParserAttempt(recognized=False)
    header = HEADER.fullmatch(raw_message)
    if header is None:
        return ParserAttempt(True, PARSER_NAME, reason="invalid_filterlog_header", malformed=True)
    values = header.groupdict()
    hostname = values["hostname"]
    if hostname is not None and "pfsense" not in hostname.lower():
        return ParserAttempt(True, PARSER_NAME, reason="unsupported_firewall_vendor")
    if hostname is None and source_host is not None and "opnsense" in source_host.lower():
        return ParserAttempt(True, PARSER_NAME, reason="unsupported_firewall_vendor")
    device_name = hostname or source_host
    fields = next(csv.reader([values["payload"]], strict=True))
    if len(fields) < 20:
        return ParserAttempt(True, PARSER_NAME, reason="short_filterlog_record", malformed=True)
    action = fields[6].lower()
    if action != "block":
        return ParserAttempt(True, PARSER_NAME, reason="unsupported_filterlog_action")
    if fields[8] != "4":
        return ParserAttempt(True, PARSER_NAME, reason="unsupported_filterlog_ip_version")
    protocol = fields[16].lower()
    source_port: int | None
    destination_port: int | None
    if protocol in {"tcp", "udp"}:
        if len(fields) < 22:
            return ParserAttempt(
                True, PARSER_NAME, reason="missing_filterlog_ports", malformed=True
            )
        source_port = _port(fields[20])
        destination_port = _port(fields[21])
    elif protocol == "icmp":
        if len(fields) < 21 or not fields[20]:
            return ParserAttempt(
                True, PARSER_NAME, reason="missing_filterlog_icmp_data", malformed=True
            )
        source_port = None
        destination_port = None
    else:
        return ParserAttempt(True, PARSER_NAME, reason="unsupported_filterlog_protocol")

    event = NormalizedEvent(
        timestamp=parse_timestamp_without_year(
            values["month"],
            values["day"],
            values["clock"],
            received_at,
            source_timezone,
        ),
        received_at=received_at,
        vendor=EventVendor.PFSENSE,
        product="pfSense",
        event_type=EventType.ACL_DENY,
        severity=EventSeverity.MEDIUM,
        outcome=EventOutcome.DENIED,
        device_name=device_name,
        message=values["payload"],
        raw_message=raw_message,
        rule_id=fields[0],
        rule_tracker=fields[3] or None,
        interface_name=fields[4],
        source_ip=fields[18],
        destination_ip=fields[19],
        source_port=source_port,
        destination_port=destination_port,
        protocol=protocol,
        direction=fields[7].lower(),
        action=action,
        vendor_severity=action,
        parser_name=PARSER_NAME,
    )
    return ParserAttempt(True, PARSER_NAME, event=event)
