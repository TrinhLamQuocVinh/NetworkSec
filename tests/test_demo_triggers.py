"""Verify that backstage demo trigger payloads parse and correlate cleanly."""

from __future__ import annotations

import os
import re
import shutil
import socket
import subprocess
import sys
import threading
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

    ssh_raw_with_pri = (
        "<131>2026-12-14T02:10:00Z R1 system,error,critical "
        "login failure for user admin from 203.0.113.45 via ssh"
    )
    ssh_raw_stripped = ssh_raw_with_pri.split(">", 1)[1]
    for raw_line in (ssh_raw_with_pri, ssh_raw_stripped):
        ssh_parsed = parse_syslog(raw_line, source_host="127.0.0.1", received_at=t0)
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


def _find_working_bash() -> str | None:
    candidates: list[str] = []
    which_bash = shutil.which("bash")
    if which_bash and "system32" not in which_bash.lower():
        candidates.append(which_bash)
    git_bin = shutil.which("git")
    if git_bin:
        git_root = Path(git_bin).resolve().parent.parent
        candidates.append(str(git_root / "bin" / "bash.exe"))
        candidates.append(str(git_root / "usr" / "bin" / "bash.exe"))
    candidates.extend(
        [
            r"C:\Program Files\Git\bin\bash.exe",
            r"D:\TINLAB\Git\bin\bash.exe",
            "/bin/bash",
        ]
    )
    for cand in candidates:
        if not cand or not Path(cand).is_file():
            continue
        probe = subprocess.run(
            [cand, "-c", "true"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if probe.returncode == 0:
            return cand
    return None


def _strip_syslog_pri(line: str) -> str:
    return re.sub(r"^<[0-9]{1,3}>", "", line, count=1)


def test_preflight_and_trigger_script_contracts(tmp_path: Path) -> None:
    preflight_path = Path("scripts/preflight_check.sh")
    trigger_path = Path("scripts/trigger_incident.sh")
    mkcert_path = Path("infra/caddy/setup_mkcert_ubuntu.sh")

    for script_path in (preflight_path, trigger_path, mkcert_path):
        raw_bytes = script_path.read_bytes()
        assert b"\r\n" not in raw_bytes, f"CRLF line endings found in {script_path}"
        text = raw_bytes.decode("utf-8")
        assert "soc.vnpt-lab.local" not in text
        assert "SOC_" not in text
        assert re.search(r"\bsoc\b", text, re.IGNORECASE) is None

    preflight = preflight_path.read_text(encoding="utf-8")
    for token in (
        "006_backend_operations.sql",
        "010_telegram_control_plane.sql",
        "/ready",
        "/api/health",
        "ss -lnt",
        "ss -lnu",
        "10.10.0.1",
        "10.10.0.2",
        "10.10.10.1",
        "10.10.10.10",
        "10.10.20.1",
        "10.10.20.10",
        "10.10.99.1",
        "10.10.99.2",
        "getMe",
        "MemAvailable",
        "SwapTotal",
        "SwapFree",
        "--strict-gns3",
        "C_GREEN",
        "C_YELLOW",
        "C_RED",
    ):
        assert token in preflight

    trigger = trigger_path.read_text(encoding="utf-8")
    for token in (
        "ospf-down",
        "ospf-up",
        "unauthorized-scan",
        "--mode",
        "--proto",
        "--dry-run",
        "<131>${ISO_TS} R1 system,error,critical login failure",
    ):
        assert token in trigger

    bash_bin = _find_working_bash()
    if bash_bin is None:
        return

    for script_path in (preflight_path, trigger_path, mkcert_path):
        syntax = subprocess.run(
            [bash_bin, "-n", script_path.as_posix()],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        assert syntax.returncode == 0, syntax.stderr

    env = {
        **os.environ,
        "PYTHON_BIN": Path(sys.executable).as_posix(),
        "NO_COLOR": "1",
    }

    for help_args in ([preflight_path.as_posix(), "--help"], [trigger_path.as_posix(), "--help"]):
        res = subprocess.run(
            [bash_bin, *help_args],
            capture_output=True,
            text=True,
            env=env,
            timeout=10,
            check=False,
        )
        assert res.returncode == 0, res.stderr

    for action in ("ospf-down", "ospf-up", "unauthorized-scan"):
        dry = subprocess.run(
            [bash_bin, trigger_path.as_posix(), action, "--mode", "lab", "--dry-run"],
            capture_output=True,
            text=True,
            env=env,
            timeout=10,
            check=False,
        )
        assert dry.returncode == 0, dry.stderr
        assert "[DRY-RUN]" in dry.stdout

    # Live UDP socket round-trip for all 3 actions -> parse_syslog -> CorrelationEngine
    received: list[str] = []
    stop_event = threading.Event()
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as srv:
        srv.bind(("127.0.0.1", 0))
        srv.settimeout(0.05)
        udp_port = srv.getsockname()[1]

        def _drain() -> None:
            while not stop_event.is_set() or True:
                try:
                    data, _ = srv.recvfrom(8192)
                    received.append(data.decode("utf-8"))
                except TimeoutError:
                    if stop_event.is_set():
                        break
                except OSError:
                    break

        worker = threading.Thread(target=_drain, daemon=True)
        worker.start()
        try:
            for action in ("ospf-down", "ospf-up", "unauthorized-scan"):
                run = subprocess.run(
                    [
                        bash_bin,
                        trigger_path.as_posix(),
                        action,
                        "--host",
                        "127.0.0.1",
                        "--port",
                        str(udp_port),
                        "--proto",
                        "udp",
                    ],
                    capture_output=True,
                    text=True,
                    env=env,
                    timeout=20,
                    check=False,
                )
                assert run.returncode == 0, f"{action} failed: {run.stderr}"
        finally:
            stop_event.set()
            worker.join(timeout=2)

    assert len(received) == 32
    engine = CorrelationEngine.from_files(
        tmp_path / "live_udp_corr.db", Path("config/correlation_rules.ubuntu-demo.yaml")
    )
    now = datetime.now(UTC)

    # First 2 datagrams: ospf-down (R1 & R2)
    down_results = []
    for idx, raw in enumerate(received[:2]):
        parsed = parse_syslog(
            _strip_syslog_pri(raw),
            source_host="127.0.0.1",
            received_at=now + timedelta(seconds=idx),
        )
        assert parsed.status is ParseStatus.PARSED and parsed.event is not None
        down_results.append(engine.process(parsed.event))
    assert down_results[1].ospf is not None
    ospf_incident_id = down_results[1].ospf.incidents[0].incident_id
    assert len(down_results[1].ospf.incidents[0].reporters) == 2
    assert down_results[1].ospf.incidents[0].recovered_at is None

    # Next 2 datagrams: ospf-up (R1 & R2)
    up_results = []
    for idx, raw in enumerate(received[2:4], start=5):
        parsed = parse_syslog(
            _strip_syslog_pri(raw),
            source_host="127.0.0.1",
            received_at=now + timedelta(seconds=idx),
        )
        assert parsed.status is ParseStatus.PARSED and parsed.event is not None
        up_results.append(engine.process(parsed.event))
    assert up_results[1].ospf is not None
    assert up_results[1].ospf.incidents[0].incident_id == ospf_incident_id
    assert up_results[1].ospf.incidents[0].recovered_at is not None

    # Final 28 datagrams: 22 FW1-pfSense blocks + 6 R1 SSH login failures
    rule_hits: dict[str, set[str]] = {}
    for idx, raw in enumerate(received[4:], start=10):
        parsed = parse_syslog(
            _strip_syslog_pri(raw),
            source_host="127.0.0.1",
            received_at=now + timedelta(seconds=idx),
        )
        assert parsed.status is ParseStatus.PARSED and parsed.event is not None
        corr = engine.process(parsed.event)
        assert corr.matched and corr.alert is not None
        rule_hits.setdefault(corr.alert.rule_id, set()).add(corr.alert.device_name)

    assert rule_hits.get("repeated-firewall-denies") == {"FW1-pfSense"}
    assert rule_hits.get("repeated-login-failures") == {"R1"}
