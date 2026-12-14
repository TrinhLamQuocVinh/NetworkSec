"""Verify that backstage demo trigger payloads parse and correlate cleanly."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import yaml

from app.parsers.dispatcher import parse_syslog
from app.schemas.event import ParseStatus
from app.services.correlation import CorrelationEngine


def test_demo_trigger_ospf_down_and_recovery_correlates_dual_chr(tmp_path: Path) -> None:
    rules_path = Path("config/correlation_rules.ubuntu-demo.yaml")
    engine = CorrelationEngine.from_files(tmp_path / "corr.db", rules_path)
    t0 = datetime(2026, 12, 14, 2, 0, 0, tzinfo=UTC)

    r1_down = (
        "<134>2026-12-14T02:00:00Z R1 route,ospf,error "
        "edge-v2 { version: 2 router-id: 192.0.2.1 } backbone { 0.0.0.0 } "
        "interface { p2p 198.51.100.1%ether3 } "
        "neighbor { router-id: 192.0.2.2 state: Full } state change to Down"
    )
    r2_down = (
        "<134>2026-12-14T02:00:01Z R2 route,ospf,error "
        "edge-v2 { version: 2 router-id: 192.0.2.2 } backbone { 0.0.0.0 } "
        "interface { p2p 198.51.100.2%ether4 } "
        "neighbor { router-id: 192.0.2.1 state: Full } state change to Down"
    )
    r1_up = (
        "<134>2026-12-14T02:00:05Z R1 route,ospf,info "
        "edge-v2 { version: 2 router-id: 192.0.2.1 } backbone { 0.0.0.0 } "
        "interface { p2p 198.51.100.1%ether3 } "
        "neighbor { router-id: 192.0.2.2 state: Loading } state change to Full"
    )
    r2_up = (
        "<134>2026-12-14T02:00:06Z R2 route,ospf,info "
        "edge-v2 { version: 2 router-id: 192.0.2.2 } backbone { 0.0.0.0 } "
        "interface { p2p 198.51.100.2%ether4 } "
        "neighbor { router-id: 192.0.2.1 state: Loading } state change to Full"
    )

    p1 = parse_syslog(r1_down, source_host="R1", received_at=t0)
    p2 = parse_syslog(r2_down, source_host="R2", received_at=t0 + timedelta(seconds=1))
    assert p1.status is ParseStatus.PARSED and p1.event is not None
    assert p2.status is ParseStatus.PARSED and p2.event is not None

    res1 = engine.process(p1.event)
    res2 = engine.process(p2.event)
    assert res1.ospf is not None and res1.ospf.adjacency.link_id == "r1-r2-transit"
    assert res2.ospf is not None
    assert res2.ospf.incidents[0].incident_id == res1.ospf.incidents[0].incident_id
    assert len(res2.ospf.incidents[0].reporters) == 2

    u1 = parse_syslog(r1_up, source_host="R1", received_at=t0 + timedelta(seconds=5))
    u2 = parse_syslog(r2_up, source_host="R2", received_at=t0 + timedelta(seconds=6))
    assert u1.event is not None and u2.event is not None
    rec1 = engine.process(u1.event)
    rec2 = engine.process(u2.event)
    assert rec1.ospf is not None and rec1.ospf.incidents[0].recovered_at is None
    assert rec2.ospf is not None and rec2.ospf.incidents[0].recovered_at is not None


def test_demo_trigger_unauthorized_scan_and_login_failure_parse_and_aggregate(
    tmp_path: Path,
) -> None:
    rules_path = Path("config/correlation_rules.ubuntu-demo.yaml")
    engine = CorrelationEngine.from_files(tmp_path / "scan.db", rules_path)
    t0 = datetime(2026, 12, 14, 2, 10, 0, tzinfo=UTC)

    fw_raw = (
        "Dec 14 02:10:00 FW1-pfSense filterlog[1082]: "
        "100200,,,9001,em0,match,block,in,4,0x0,,64,1,0,none,6,tcp,60,"
        "203.0.113.45,10.10.10.10,49201,22,0"
    )
    fw_parsed = parse_syslog(fw_raw, source_host="FW1-pfSense", received_at=t0)
    assert fw_parsed.status is ParseStatus.PARSED and fw_parsed.event is not None
    fw_corr = engine.process(fw_parsed.event)
    assert fw_corr.matched and fw_corr.alert is not None
    assert fw_corr.alert.rule_id == "repeated-firewall-denies"
    assert fw_corr.alert.device_name == "FW1-pfSense"

    ssh_raw = (
        "dec/14/2026 02:10:00 system,error,critical "
        "login failure for user admin from 203.0.113.45 via ssh"
    )
    ssh_parsed = parse_syslog(ssh_raw, source_host="R1", received_at=t0)
    assert ssh_parsed.status is ParseStatus.PARSED and ssh_parsed.event is not None
    ssh_corr = engine.process(ssh_parsed.event)
    assert ssh_corr.matched and ssh_corr.alert is not None
    assert ssh_corr.alert.rule_id == "repeated-login-failures"
    assert ssh_corr.alert.device_name == "R1"


def test_one_origin_caddy_nginx_and_compose_contracts() -> None:
    caddy = Path("infra/caddy/Caddyfile").read_text(encoding="utf-8")
    assert "http://nem.vnpt-lab.local" in caddy
    assert "https://nem.vnpt-lab.local" in caddy
    assert "{$NEM_CERT_DIR:/etc/caddy/certs}/nem.vnpt-lab.local.pem" in caddy
    assert "Strict-Transport-Security" in caddy
    assert "redir /grafana /grafana/ permanent" in caddy
    assert "reverse_proxy 127.0.0.1:8000" in caddy
    assert "reverse_proxy 127.0.0.1:3000" in caddy
    assert "reverse_proxy 127.0.0.1:8080" in caddy

    nginx = Path("infra/caddy/nginx-nem.vnpt-lab.local.conf").read_text(encoding="utf-8")
    assert "listen 443 ssl http2;" in nginx
    assert "Strict-Transport-Security" in nginx
    assert "location = /grafana" in nginx
    assert "proxy_pass http://127.0.0.1:8000;" in nginx
    assert "proxy_pass http://127.0.0.1:3000;" in nginx
    assert "proxy_pass http://127.0.0.1:8080;" in nginx

    compose_override = yaml.safe_load(Path("compose.1origin.yaml").read_text(encoding="utf-8"))
    dash_env = compose_override["services"]["dashboard"]["environment"]
    graf_env = compose_override["services"]["grafana"]["environment"]
    assert dash_env["APP_URL"] == "https://nem.vnpt-lab.local"
    assert dash_env["MOCK_MODE"] == "false"
    assert dash_env["SESSION_HTTPS_ONLY"] == "true"
    assert dash_env["TRUSTED_HOSTS"] == "nem.vnpt-lab.local,127.0.0.1,localhost"
    assert graf_env["GF_SERVER_ROOT_URL"] == "https://nem.vnpt-lab.local/grafana/"
    assert graf_env["GF_SERVER_SERVE_FROM_SUB_PATH"] == "true"
    assert graf_env["GF_SECURITY_COOKIE_SECURE"] == "true"

    mkcert_script = Path("infra/caddy/setup_mkcert_ubuntu.sh").read_text(encoding="utf-8")
    assert "rootCA.crt" in mkcert_script
    assert "--install-system" in mkcert_script

    preflight = Path("scripts/preflight_check.sh").read_text(encoding="utf-8")
    assert "/grafana/api/health" in preflight
    assert "/manifest.webmanifest" in preflight

    for cfg_path in [
        Path("compose.1origin.yaml"),
        *Path("infra/caddy").glob("*"),
    ]:
        if cfg_path.is_file():
            content = cfg_path.read_text(encoding="utf-8")
            assert "soc.vnpt-lab.local" not in content
            assert "SOC_CERT_DIR" not in content
            assert "SOC_DOMAIN" not in content
