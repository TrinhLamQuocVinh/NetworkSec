#!/usr/bin/env python3
"""NetworkSec lab connectivity verification script for Native KVM and VMware/GNS3 VM."""

from __future__ import annotations

import argparse
import os
import subprocess

PROFILES: dict[str, list[tuple[str, str]]] = {
    "native-kvm": [
        ("R1 (TAP ether3)", "192.168.100.2"),
        ("R1 (OSPF Core)", "10.10.0.1"),
        ("R2 (OSPF Core)", "10.10.0.2"),
        ("FW1-pfSense (WAN)", "10.10.254.2"),
        ("FW1-pfSense (MGMT)", "10.10.10.1"),
        ("Admin-Host (VLAN 10)", "10.10.10.10"),
        ("PC-Users (VLAN 20)", "10.10.20.10"),
        ("Servers (VLAN 30)", "10.10.30.10"),
    ],
    "vmware": [
        ("pfSense (LAN Transit)", "10.10.0.1"),
        ("MikroTik (Uplink)", "10.10.0.2"),
        ("PC1 (VLAN 10)", "10.10.10.10"),
        ("PC2 (VLAN 20)", "10.10.20.10"),
        ("PC3 (VLAN 30)", "10.10.30.10"),
        ("MikroTik (MGMT VLAN 99)", "10.10.99.1"),
        ("Switch (SVI VLAN 99)", "10.10.99.2"),
    ],
}


def parse_env_targets(raw: str) -> list[tuple[str, str]]:
    """Parse comma-separated `label=ip` entries from LAB_PING_TARGETS."""
    targets: list[tuple[str, str]] = []
    for item in raw.split(","):
        item = item.strip()
        if not item:
            continue
        if "=" in item:
            name, ip = item.split("=", 1)
            targets.append((name.strip() or ip.strip(), ip.strip()))
        else:
            targets.append((item, item))
    return targets


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Verify ICMP reachability across GNS3 lab devices."
    )
    parser.add_argument(
        "--profile",
        choices=sorted(PROFILES.keys()),
        default="native-kvm",
        help="Lab addressing profile to check (default: native-kvm).",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    env_raw = os.getenv("LAB_PING_TARGETS", "").strip()
    targets = parse_env_targets(env_raw) if env_raw else PROFILES[args.profile]

    print("=" * 65)
    print(f"   LAB CONNECTIVITY CHECK (profile={args.profile})   ")
    print("=" * 65)
    print(f"{'DEVICE':32} | {'IP ADDRESS':15} | {'STATUS':10}")
    print("-" * 65)

    passed = 0
    total = len(targets)

    for name, ip in targets:
        res = subprocess.run(
            ["ping", "-c", "2", "-W", "1", ip],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        if res.returncode == 0:
            status = "\033[92mPASS (OK)\033[0m"
            passed += 1
        else:
            status = "\033[91mFAIL\033[0m"
        print(f"{name:32} | {ip:15} | {status}")

    print("-" * 65)
    if passed == total:
        print(f"\033[92m[OK] {passed}/{total} lab endpoints reachable.\033[0m")
        print("=" * 65)
        return 0

    print(f"\033[93m[WARN] {total - passed}/{total} lab endpoints did not reply to ICMP.\033[0m")
    print("=" * 65)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
