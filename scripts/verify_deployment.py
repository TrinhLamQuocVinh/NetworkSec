"""Check the published readiness endpoints of a running loopback deployment."""

from __future__ import annotations

import argparse
import time

import httpx


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    defaults = {"api": 8000, "loki": 3100, "grafana": 3000}
    for service, port in defaults.items():
        parser.add_argument(f"--{service}-port", type=int, default=port)
    args = parser.parse_args()
    ports = {service: getattr(args, f"{service}_port") for service in defaults}
    if any(not 1 <= port <= 65535 for port in ports.values()):
        parser.error("ports must be between 1 and 65535")

    paths = {"api": "/health", "loki": "/ready", "grafana": "/api/health"}
    pending = dict(ports)
    last_result = dict.fromkeys(pending, "no response")
    deadline = time.monotonic() + 30
    with httpx.Client(trust_env=False) as client:
        while pending and (remaining := deadline - time.monotonic()) > 0:
            for service, port in tuple(pending.items()):
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    break
                try:
                    response = client.get(
                        f"http://127.0.0.1:{port}{paths[service]}", timeout=min(remaining, 2)
                    )
                except httpx.RequestError as exc:
                    last_result[service] = type(exc).__name__
                    continue
                last_result[service] = f"HTTP {response.status_code}"
                if response.status_code == 200:
                    print(f"{service}: ready")
                    del pending[service]
            if pending:
                time.sleep(min(1, max(0, deadline - time.monotonic())))
    for service in pending:
        print(f"{service}: not ready ({last_result[service]})")
    return int(bool(pending))


if __name__ == "__main__":
    raise SystemExit(main())
