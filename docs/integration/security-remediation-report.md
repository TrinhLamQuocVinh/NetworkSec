# Container security remediation

## Summary

The PostgreSQL build keeps server 17.12, the Debian Bookworm runtime, the official Docker entrypoint
and the existing data mount. [The PostgreSQL Dockerfile](../../docker/Dockerfile.postgres) rebuilds
the official image's `gosu` 1.20 from the same upstream source revision with Go 1.27.5. It replaces
the installed Perl `Module::Load` 0.36 file with the checksum-pinned upstream 0.40 release.
The supported PostgreSQL 17 line lists 17.12 as its current minor release. [PostgreSQL versioning](https://www.postgresql.org/support/versioning/)

Python remains on 3.12.16 slim Bookworm in both Dockerfiles. Runtime inventory found
`perl-base 5.36.0-7+deb12u4`, with no installed `perl-modules-5.36` or `Module::Load` on the
Perl module search path. The critical package matches on the Python base remain in the evidence.

## Findings and disposition

CVSS 3.1 scores below use the CISA ADP entries on the CVE records. Docker Scout scored
CVE-2025-68121 at 10.0. Other assessment sources can rate the same upstream vulnerability
differently. The assessment covers the Linux images and the declared NetworkSec entrypoints.

| CVE | CVSS | Installed in the baseline | Fixed version and remediation | Applicability and runtime exposure |
| --- | ---: | --- | --- | --- |
| [CVE-2025-68121](https://www.cve.org/CVERecord?id=CVE-2025-68121) | 9.1 | Go stdlib 1.24.6 in PostgreSQL's `gosu` 1.20 | Go 1.24.13 or 1.25.7 in the affected maintenance lines. Rebuilt `gosu` with 1.27.5. | Affects Go TLS session handling. NetworkSec uses `gosu` to drop privileges before executing the native PostgreSQL server. There is no Go TLS endpoint in that role. [Go advisory](https://pkg.go.dev/vuln/GO-2026-4337) |
| [CVE-2026-56857](https://www.cve.org/CVERecord?id=CVE-2026-56857) | 9.8 | Go stdlib 1.24.6 in PostgreSQL's `gosu` 1.20 | Go 1.26.9 or 1.27.2. Rebuilt with 1.27.5. | The reported path is Windows-only. Docker Desktop executes this binary as Linux/amd64. [Go advisory](https://pkg.go.dev/vuln/GO-2026-6604) |
| [CVE-2026-39821](https://www.cve.org/CVERecord?id=CVE-2026-39821) | 9.6 | Go stdlib 1.24.6 in PostgreSQL's `gosu` 1.20 | Go 1.25.13 in the affected branch. Rebuilt with 1.27.5. | The advisory concerns host-name normalization in applications using affected IDNA processing. Database traffic is handled by the PostgreSQL process. Its launch helper performs no NetworkSec hostname authorization. [Go advisory](https://pkg.go.dev/vuln/GO-2026-5026) |
| [CVE-2026-78663](https://www.cve.org/CVERecord?id=CVE-2026-78663) | 9.1 | Go stdlib 1.24.6 in PostgreSQL's `gosu` 1.20 | Go 1.26.9 in the affected branch. Rebuilt with 1.27.5. | Affects Go HTTP/2 servers. The Postgres container publishes the native database protocol on loopback. The Go helper does not serve HTTP/2. [Go advisory](https://pkg.go.dev/vuln/GO-2026-6612) |
| [CVE-2026-151128](https://www.cve.org/CVERecord?id=CVE-2026-151128) | 9.8 | PostgreSQL `perl` and `perl-modules-5.36` 5.36.0-7+deb12u4 included `Module::Load` 0.36. Python's matches are against the Debian Perl source package and `perl-base`. | Module::Load 0.40. Bookworm had no fixed Debian package. The build backports 0.40 into PostgreSQL and verifies the selected module version. | The call path involves untrusted input to a Perl module loader. No PL/Perl extension was available in the tested database container and no NetworkSec route invokes the module. The affected module is absent in Python slim. [Debian tracker](https://security-tracker.debian.org/tracker/CVE-2026-151128) |
| [CVE-2026-151129](https://www.cve.org/CVERecord?id=CVE-2026-151129) | 9.1 | Same PostgreSQL and Python package attribution as CVE-2026-151128 | Module::Load 0.40. Same verified backport and package-level residual reporting. | The advisory requires an application to pass untrusted module names to the loader. PostgreSQL's packaged copy was present before the fix. Python has no loadable affected module in this image. [Debian tracker](https://security-tracker.debian.org/tracker/CVE-2026-151129) |

## Verification and residual risk

- The rebuilt PostgreSQL container reported PostgreSQL 17.12, `gosu` 1.20 compiled with Go 1.27.5,
  successful privilege drop to UID 999, and `Module::Load` version 0.40 at its normal system path.
  Debian's package checksum check identifies the replaced module file. The package identity is
  preserved for scanner reporting and future package updates.
- The unchanged Python base was reproduced by digest. A Perl module import check could not locate
  `Module/Load.pm`; the deployed dashboard inventory also found no copy under its system Perl and
  Python runtime paths. Switching Python to Alpine would change libc and wheel compatibility to
  remove package matches for an absent component. The release keeps the validated Bookworm base.
- The stock 17.12 Bookworm digest reproduced all six original critical matches. The stock
  17.12 Alpine candidate still matched the four Go advisories. The derivative keeps the glibc
  database environment and updates the two affected runtime files.
- The direct Docker Scout scan of the hardened image still reports six critical advisory rules
  and 60 high. Its four Go findings cite `/usr/local/bin/gosu` as Go 1.24.6. An independent
  Syft scan of the exported image's effective filesystem identifies that same path as Go
  1.27.5, with no 1.24.6 package. Scanning that SBOM with Scout reports only the two Perl
  critical package findings. The in-container version and the filesystem SBOM agree on
  the rebuilt binary. Both scanner reports were retained with their original findings.
- The in-container Perl module hash matched the file extracted from the pinned 0.40 tarball
  (`9e5fdc4a9afe31243056c69a9bd1e6b642181697c9ea54e4c2f04b4d6d5f35a8`).
  The rebuilt production and development Python SBOMs returned the same two Perl advisories
  against Debian package metadata. The affected file was absent in both images.
- Treat package metadata findings as residual scanner findings. Rebuild and repeat the module
  and toolchain inventory if an image or version changes. If a future Python image installs
  full Perl or a database adds PL/Perl, re-evaluate the affected module and its reachable inputs.
  Keep database access on loopback and the isolated Compose network, the restricted Grafana reader,
  and the existing server-side API roles.

## Reproduce

```bash
docker build --file docker/Dockerfile.postgres --tag network-event-management-postgres:release-check .
docker run --rm --network none --entrypoint gosu network-event-management-postgres:release-check --version
docker run --rm --network none --entrypoint perl network-event-management-postgres:release-check -e 'use Module::Load 0.40; print "$Module::Load::VERSION\n"'
docker scout cves --platform linux/amd64 --only-severity critical,high --format sarif --output postgres-remediation.sarif local://network-event-management-postgres:release-check
docker image save --output postgres-remediation.tar network-event-management-postgres:release-check
syft scan docker-archive:postgres-remediation.tar --scope squashed --output syft-json=postgres-filesystem.json
docker scout cves --only-severity critical --format sarif --output postgres-filesystem.sarif sbom://postgres-filesystem.json
docker scout cves --platform linux/amd64 --only-severity critical --format sarif --output python-base.sarif registry://python:3.12.16-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2
```

The two source pins are the [gosu 1.20 release](https://github.com/tianon/gosu/releases/tag/1.20)
and [Module::Load 0.40](https://fastapi.metacpan.org/v1/release/BINGOS/Module-Load-0.40).
This assessment does not cover all optional PostgreSQL extensions, all architectures, or all
configuration choices outside the shipped Compose model.
