# Audit và nghiệm thu NetworkSec N4.2

Ngày kiểm tra 2026-12-23. Nhánh `grafana-only`, baseline và HEAD `024e21d1ad03575d52f935876dd9c4191ba2e0ad`. `origin/grafana-only` được xác nhận qua GitHub tại cùng revision. Phần sửa nằm trong working tree. Baseline Git sạch. `AGENTS.md` hiện diện cục bộ và nằm trong `.gitignore`.

## Kết luận

Kiểm tra phần mềm và triển khai cô lập chạy trên Windows 11, Python 3.12.10, Docker Engine Linux 29.9.3 và Compose 5.7.0. Docker Desktop được bật sau khi chủ máy cho phép. Các project audit dùng cổng loopback, image tag và volume riêng. Dữ liệu đầu vào là fixture tổng hợp. Các container project hiện hữu được giữ ở trạng thái dừng ban đầu.

Kiến trúc dùng sáu service mặc định `postgres`, `loki`, `grafana`, `rsyslog`, `api`, `processor` với tổng giới hạn 1.536 MiB. Ba service tùy chọn là `bot`, `mock` và `syslog-generator`. Bảy volume giữ các vai trò lưu trữ cũ. rsyslog tạo raw spool và envelope JSONL. Processor dùng SQLite cho checkpoint, receipt, DLQ và journal tương quan. Loki lưu event versions 1.0/1.1. PostgreSQL giữ catalog, incident, evidence reference, audit và outbox. Grafana là UI duy nhất. FastAPI giữ API JSON bearer/RBAC và Telegram test dùng gateway giả lập.

Image Linux/amd64 trong lần chạy audit:

| Image | Registry digest |
| --- | --- |
| `postgres:17.12-bookworm` | `sha256:837bed18782820fe967067cb5328b02b0d9992c1be9a37ee0c9c492cfc03af3b` |
| Loki baseline `grafana/loki:3.7.0` | `sha256:c316b7c7589a5eeca843b6926c7446149d18300b79ac8538dc4ae063bc478da2` |
| Loki patch `grafana/loki:3.7.11` | `sha256:4c86f2ad5003304c8da84d29da2279b04eb999d716f8089c88e4fa4a44b0781e` |
| Grafana baseline `grafana/grafana:13.3.0` | `sha256:488984b716c0862639f91a698adbe2862677a5a07bad42da5f03f3030883b205` |
| Grafana patch `grafana/grafana:13.3.4` | `sha256:c6919b5b2ffb5faddc76c9080460a7048ae24b88978458248756841e510121b5` |
| `rsyslog/rsyslog:2026-04` | `sha256:0c2960a55e1ee518d09385dbf06703a770e13cd064d46177256b7dad6374a2b2` |

Ubuntu VM đích và đường thu Syslog từ hai CHR cần nghiệm thu riêng. GNS3 v2.2.61 trả HTTP 200 trong lần kiểm tra chỉ đọc đầu tiên. Project đang mở có tám node, tám link, khác snapshot tám node, bảy link trong Git. Controller không phản hồi ở lần kiểm tra sau. Chưa xác nhận guest, adjacency, nguồn Syslog hoặc đường tới Ubuntu.

## Tài liệu và kiểm kê triển khai

| Tài liệu | Yêu cầu, mã phụ trách và bằng chứng |
| --- | --- |
| [README](../README.md), [Architecture](architecture.md), [Grafana-only refactor](grafana-only-refactor.md) | `compose.yaml`, Dockerfile, `app/main.py` và router xác nhận Grafana-only. Cập nhật trạng thái commit lịch sử của refactor và diễn đạt bảo đảm replay. |
| [Syslog](syslog_collection.md), [Processor](processor.md), [Parsing](parsing.md) | `infra/rsyslog`, `app/processor`, `app/parsers`, `app/schemas/event.py`. Unit fixtures xác minh MikroTik, Cisco và pfSense theo định dạng tài liệu. Test Docker đối chiếu raw TCP/UDP, checkpoint, DLQ và replay. Trường hợp unknown/malformed giữ bằng chứng trong spool. |
| [Correlation](correlation.md), [Rules](rules_catalog.md), [Storage](storage.md) | `config/correlation_rules.yaml`, `app/services/{correlation,ospf_correlation,managed_rules}.py`, `app/storage/{postgres,backend,interface_state}.py`, migrations 001–010. Integration kiểm tra thứ tự event time, replay, operator ACK/Resolve, recovery mới hơn Down, history và evidence. `ospf.links` trống cho đến khi có mapping được xác nhận. |
| [API](api-contract.md), [Cursor](api.md), [Security review](backend-security-review.md), [Findings cũ](backend-security-findings.md) | `app/main.py`, `app/web`, `app/schemas`. OpenAPI versioned và hợp đồng bearer giữ nguyên. Test kiểm tra 401/403, session revocation, CORS, giới hạn body, lỗi 422, CSV và quyền raw detail. Tài liệu legacy về cookie/Jinja mô tả revision trước. |
| [KPI](kpi-contract.md), [Grafana](grafana-integration.md), [Notifications](dashboard_notifications.md) | Dashboard JSON và provisioning tại `infra/grafana`, bảy PostgreSQL view, `app/services/grafana.py` và `app/bot`. Role Grafana chỉ đọc view; API chịu trách nhiệm ACK/Resolve. PostgreSQL và Loki có quyền truy cập độc lập với role API. Test Telegram không gửi đến chat thật. |
| [Deployment](deployment.md), [Ubuntu checklist](ubuntu-deployment-checklist.md), [Testing](testing.md), [Performance](performance.md), [QA matrix](qa/TEST_MATRIX.md) | `Makefile`, `pyproject.toml`, `.github/workflows/quality.yml`, `scripts` và `tests`. Deployment từng ghi migration 001–005. Runbook hiện chỉ rõ 001–010 và cổng health. Báo cáo lịch sử cung cấp kỳ vọng kiểm thử. |
| [GNS3](../gns3/README.md), [Phase 7](../gns3/docs/phase7-syslog-integration.md), [Live evidence](evidence/gns3-validation/README.md) | Snapshot, VLAN/IP plan, cấu hình mẫu, backup/restore và `tests/test_gns3_phase7.py`. Snapshot có một CHR và switch built-in, thiết kế đích cần hai CHR và mapping được xác nhận. Kết quả snapshot và fixture được ghi riêng với thử nghiệm thiết bị live. |

## Sổ vấn đề

| ID | Mức / trạng thái | Bằng chứng, nguyên nhân, sửa và hồi quy |
| --- | --- | --- |
| NS-01 | P1 · CONFIRMED · FIXED | Compose fresh `up --wait` dừng khi Loki báo `mkdir /tmp/loki/rules: permission denied`. UID 10001 cần thư mục dữ liệu ghi được. Chuyển destination và filesystem paths sang `/loki`, nơi image đặt owner. Giữ `loki-data`. Static regression và cold start trên volume mới. [Compose](../compose.yaml) · [Loki config](../infra/loki/loki.yaml) · [Dockerfile upstream](https://github.com/grafana/loki/blob/main/cmd/loki/Dockerfile) |
| NS-02 | P1 · CONFIRMED · FIXED | Cold start tiếp theo thấy Loki healthcheck config đã xanh trong khi `/ready` chưa sẵn sàng. Processor thoát và Compose báo lỗi; processor tự hồi phục sau bốn restart. Thêm đợi readiness tối đa 45 giây và dùng PostgreSQL probe TCP để qua đúng server phục vụ app. Unit checks cho retry/timeout và cold start với restart count. [Entry point](../app/processor/__main__.py) · [PostgreSQL readiness](https://www.postgresql.org/docs/17/app-pg-isready.html) |
| NS-03 | P1 · CONFIRMED · FIXED | Regression gửi phản hồi HTTP 400 loại `greater_than_max_sample_age` làm worker giữ offset, chặn event kế tiếp. Adapter từng nhận diện riêng cửa sổ thứ tự từng stream. Hai loại từ chối timestamp vĩnh viễn đi vào DLQ trước correlation, giữ nguyên lý do cũ và thêm `loki_entry_too_old`. Regression kiểm tra record, DLQ, offset và event kế tiếp. [Loki troubleshooting](https://grafana.com/docs/loki/latest/operations/troubleshooting/troubleshoot-ingest/) |
| NS-04 | P2 · CONFIRMED · FIXED | Spool chứa đầu dòng oversized chưa có newline làm worker checkpoint qua phần cuối file sớm và tách bằng chứng khi writer ghi tiếp. Regression ghi từng phần, restart worker và xác nhận một DLQ record với byte range đầy đủ. [Spool reader](../app/processor/worker.py) · [Test](../tests/test_processor.py) |
| NS-05 | P1 · CONFIRMED · FIXED | Trình duyệt với time range có dữ liệu nhận 400 ở cả ba panel Network Event Operations. `:regex` escape `.*` thành chuỗi LogQL không hợp lệ. Severity và event type dùng native All. Device regex được truyền qua percent encoding và giải mã trong template LogQL. Integration test chạy cả ba query trên Loki và kiểm tra device filter. [Dashboard](../infra/grafana/dashboards/network-events.json) · [Grafana variable formats](https://grafana.com/docs/grafana/latest/dashboards/variables/variable-syntax/) · [LogQL template functions](https://grafana.com/docs/loki/latest/query/template_functions/) |
| NS-06 | P2 · CONFIRMED · FIXED | Tên DB, user và password bị đưa thẳng vào chuỗi key/value của libpq. Mật khẩu có khoảng trắng cần quoting bổ sung và có thể làm app mất kết nối. Compose chuyển các giá trị riêng qua `PGDATABASE`, `PGUSER` và `PGPASSWORD`, giữ `POSTGRES_DSN` cho cách chạy ngoài Compose. Test config và migration/runtime dùng password test có khoảng trắng và `#`. [libpq defaults](https://www.postgresql.org/docs/17/libpq-envars.html) |
| NS-07 | P1 · CONFIRMED · FIXED | Compose 5.7 diễn giải comment sau assignment rỗng trong `.env.example` thành giá trị thực của bốn biến xác thực và các tùy chọn khác. Chuyển comment sang dòng riêng và thêm regression cho biến bí mật trống. Grafana dừng với mã 64 và thông báo cố định nếu `GRAFANA_ADMIN_PASSWORD` rỗng. Test kiểm tra cờ blank mà không in resolved values, guard khởi động, và login bằng tài khoản tổng hợp đã cấu hình. [Template](../.env.example) · [Grafana sign-in](https://grafana.com/docs/grafana/latest/setup-grafana/sign-in-to-grafana/) |
| NS-08 | P2 · CONFIRMED · FIXED | CI cũ chỉ chạy rsyslog Docker và không bật các test storage/processor; test collector dùng cổng cố định. CI mới dựng stack cô lập, smoke, chạy ba marker và giữ permission `contents: read`. Chỉ định marker cho Loki và cả 22 bài PostgreSQL OSPF để chúng được chọn đúng. Tests TCP/UDP nhận port test. Bổ sung `make smoke-test`, `make test-storage-integration` và runbook. GitHub chưa chạy bản sửa khi nó còn ở working tree. [Workflow](../.github/workflows/quality.yml) |
| NS-09 | P2 · CONFIRMED · OPEN | Identity 1.0/1.1 bỏ qua collector source. Hai nguồn có cùng các thành phần ID có thể hội tụ thành một catalog row và giữ attribution đầu tiên. Xác nhận reporter lab khác nhau; đổi identity yêu cầu versioning và kế hoạch migrate/replay. [Event identity](../app/schemas/event.py) · [Audit trước](independent-backend-audit.md#remaining-source-and-operational-gaps) |
| NS-10 | P2 · CONFIRMED · OPEN | Khôi phục giữa Loki ack và SQLite receipt có thể lặp physical push. Raw spool chưa có rotation phối hợp offset; Loki retention tự xóa chưa cấu hình. Cần ngưỡng disk, backup/restore và thiết kế rotation; không truncate spool đang sử dụng. [Recovery](processor.md#checkpoint-và-idempotency) · [Loki](../infra/loki/loki.yaml) |
| NS-11 | P2 · CONFIRMED · OPEN | Runtime PostgreSQL dùng identity khởi tạo/migration. Quyền app audit khác quyền DB owner và Grafana/Loki có ranh giới riêng. Kiểm tra role Grafana giới hạn view trên stack test. Tách role app/migration và giới hạn audience cần kế hoạch vận hành trước khi mở rộng truy cập. [Security findings](backend-security-findings.md) · [Grafana datasource permissions](https://grafana.com/docs/grafana/latest/setup-grafana/configure-security/) |
| NS-12 | P1 · ENVIRONMENT_BLOCKED | Thiếu endpoint Ubuntu được duyệt, xác nhận đường collector và topology hai CHR. Bài thu thập source device, gián đoạn adjacency, recovery, replay/restart và flapping live cần cửa sổ lab được duyệt. [Ubuntu checklist](ubuntu-deployment-checklist.md) |
| NS-13 | P2 · CONFIRMED · FIXED | Bài test restart/replay dùng `sleep(3)` rồi claim notification. Một run có 329 pass và một failure: claim đầu tiên trống khi replay còn cập nhật, claim kế tiếp lấy được aggregate. `FOR UPDATE SKIP LOCKED` có thể bỏ qua row đang được ghi. Test đợi counter checkpoint trước restart và trước claim; các assertion count và idempotency vẫn đầy đủ. [Pipeline test](../tests/integration/test_processor_pipeline.py) · [Claim query](../app/storage/postgres.py) |
| NS-14 | P1 · CONFIRMED · MITIGATED | Docker Scout báo 7 critical và 63 high findings theo package trên Grafana 13.3.0, tương ứng 4 critical và 39 high advisory duy nhất trong SARIF. Sau khi nâng và pin digest hai bản vá cùng dòng, số advisory critical của Grafana giảm từ 4 xuống 1, còn Loki giảm từ 13 xuống 0. Quyết định phát hành cần xử lý hoặc xác minh phạm vi ảnh hưởng của các advisory còn lại. [Grafana 13.3.4](https://github.com/grafana/grafana/releases/tag/v13.3.4) · [Loki 3.7.11](https://github.com/grafana/loki/releases/tag/v3.7.11) |
| NS-15 | P1 · CONFIRMED · OPEN | Quét PostgreSQL 17.12 có sáu advisory critical. Digest mới hơn của cùng tag có cùng sáu advisory critical. rsyslog 2026-04 và 2026-10 cùng báo một advisory critical. Chi tiết nằm trong SARIF. Cần chọn digest đã khắc phục hoặc xác minh phạm vi ảnh hưởng và biện pháp vận hành trước khi triển khai. PostgreSQL 17.12 là minor hiện hành của dòng 17. [PostgreSQL versioning](https://www.postgresql.org/support/versioning/) |

## Công cụ và phạm vi kiểm tra

- Dùng Context7 CLI tra Loki, Grafana, Docker Compose, PostgreSQL và Playwright. Đối chiếu tài liệu chính thức cho cấu hình startup, lỗi timestamp, dashboard variable và quyền datasource.
- Dùng Playwright MCP mở trang login Grafana. Phiên Edge tự động cục bộ dùng thông tin test từ file tạm để kiểm tra dashboard đã đăng nhập và lưu ảnh. GitHub, Docker, PostgreSQL, Loki và Grafana được kiểm tra qua `gh`, Docker CLI, SQL chỉ đọc để xác nhận quyền và HTTP API trên stack test. Không có MCP chuyên dụng cho các dịch vụ này trong phiên.
- `gh repo view`, `gh api`, `gh run list`, `gh pr list` và `gh issue list` chỉ đọc. Remote mặc định là `main` tại `55274650958efef75b65c147d8b85abc86cd21c6`. Không thấy run trên `grafana-only`; run `main` gần nhất tại baseline so sánh thành công. [Run GitHub](https://github.com/TrinhLamQuocVinh/NetworkSec/actions/runs/45354446254)
- Đối chiếu changelog OpenAPI, dependency pins, actions ghim SHA, service user/capabilities, file/spool bounds, connection timeout, SQL binding, CORS và route RBAC. Quét Python pins qua `pip-audit` và image Grafana/Loki qua Docker Scout. Kiểm tra lab service chỉ trên localhost. Logic giao dịch incident và migrations giữ nguyên checksum. [Docker Scout](https://docs.docker.com/reference/cli/docker/scout/cves/)

## Bằng chứng kiểm thử và quality gates

Các lệnh Python dùng `.venv\Scripts\python.exe` trên máy kiểm tra. Lệnh dưới đây viết `python` để dùng được trên cả Windows và Ubuntu khi virtual environment đang active.

| Phạm vi | Lệnh và kết quả |
| --- | --- |
| Baseline | `python -m ruff check app tests scripts`, `python -m ruff format --check app tests scripts`, `python -m mypy app`, `python -m pip check` và `docker compose --env-file .env.example --file compose.yaml --profile '*' config --quiet` đều exit 0. `python -m pytest -ra --cov=app` exit 0 với 285 pass, 38 skip, 70% coverage và một cảnh báo deprecation từ Starlette TestClient. |
| Tái hiện trước sửa | `python -m pytest tests/test_processor.py -k 'rejected_late_telemetry or oversized_partial' --tb=short` exit 1 với hai failure và một pass. Hai cold-start lần đầu cũng trả lỗi do quyền volume Loki và readiness processor. |
| Kiểm tra mã | Ruff lint/format, mypy, `git diff --check` và so sánh `scripts.export_openapi.build_spec()` với `docs/openapi.json` đều exit 0. |
| Cold start | `docker compose --env-file <test.env> -p networksec-audit-final up --detach --wait --wait-timeout 180` exit 0. Cả sáu service healthy, processor restart count 0. `python -m scripts.verify_deployment --api-port 18009 --loki-port 13109 --grafana-port 13009`, `rsyslogd -N1`, `pg_isready` TCP và processor heartbeat đều exit 0. PostgreSQL có đủ migrations 001–010. |
| Unit và integration | `python -m pytest -ra --cov=app --cov-report=term:skip-covered --tb=short` với ba biến `RUN_*_INTEGRATION=1` và endpoint của project cô lập exit 0. Lần coverage đầy đủ **331 pass, 0 skip, 0 deselect, 85% coverage**, chạy 368,39 giây trên image baseline. Cảnh báo duy nhất là deprecation từ Starlette TestClient. Suite bao phủ TCP/UDP, raw spool, replay 100 event, restart processor, Loki, PostgreSQL, ACK/Resolve, recovery và gateway Telegram giả lập. |
| Kiểm tra sau nâng image | `python -m pytest -ra -m 'not e2e and not syslog_integration and not storage_integration and not processor_integration' --tb=short` exit 0, **292 pass, 39 deselect**. Trên stack Grafana 13.3.4/Loki 3.7.11, trước khi bổ sung marker PostgreSQL OSPF, `python -m pytest -ra --tb=short -m 'syslog_integration or storage_integration or processor_integration' tests/integration` exit 0, **17 pass, 22 deselect**. Sau khi bổ sung marker, `python -m pytest -ra --tb=short tests/integration/test_postgres_ospf_lifecycle.py` exit 0, **22 pass**. Collect-only của biểu thức CI xác nhận đủ **39 integration case**. |
| Kiểm tra dữ liệu runtime | Sáu event RouterOS OSPF qua TCP/UDP đọc được trong catalog và Loki. Một record pfSense TCP hợp lệ vào catalog và Loki trong tối đa 0,59 giây theo lần poll và một record pfSense UDP thiếu field tạo đúng một DLQ row. Worker tiếp tục sau các reason `loki_entry_too_old` và `parse_unknown:unsupported_format`. Kiểm tra Loki sau `docker compose restart --timeout 10 loki` xác nhận `/ready` và truy vấn trả event tổng hợp cũ. |
| Bảo mật | `python -m pip_audit --no-deps --requirement requirements.txt --progress-spinner off --timeout 10` và cùng lệnh cho `requirements-dev.txt` đều exit 0 và báo không thấy advisory Python. `docker scout cves --only-severity critical,high --exit-code local://<image>` được dùng riêng cho Grafana và Loki. Grafana từ chối env password trống với exit 64. Reader đăng nhập PostgreSQL, đọc được bảy view, không có quyền ghi, đọc bảng tài khoản/aggregate hoặc CREATE trong `public`. API login, storage health và ba route UI cũ trả 404 được kiểm tra qua HTTP. |
| Grafana | Với Grafana 13.3.4 và Loki 3.7.11, HTTP API xác nhận bốn dashboard và hai datasource healthy. Edge chạy đủ 21 truy vấn SQL/LogQL với HTTP 200, cộng ba truy vấn khi bật bộ lọc Network Event Operations, không ghi nhận lỗi JavaScript từ trang. Liên kết trong bảng Incident Operations giữ incident ID và mở lại đúng dashboard. Ảnh sau nâng cấp nằm trong `artifacts/repository-audit-024e21d/grafana-13.3.4/`. |
| Hiệu năng preflight | `python -m app.benchmark --mode local --rates 100 500 1000 --duration 1 --repetitions 1` và `--mode compose --port 15514 --rates 25 50 100 --duration 1 --repetitions 1` đều exit 0. Phép đo Compose đo collector và batch parsing, không đo trực tiếp latency của processor live. |
| GNS3/Ubuntu | Kiểm tra controller GET và snapshot tĩnh đã chạy. Bài live thiết bị, Ubuntu VM, backup/restore thực tế và nghiệm thu tải mục tiêu chưa thực hiện. |

| Gate | Trạng thái | Bằng chứng và điều kiện còn thiếu |
| --- | --- | --- |
| G0 Discovery | PASS | Branch, HEAD, remote và Git baseline đã xác nhận. Docker chỉ bật sau khi được cấp phép. |
| G1 Documentation | PASS | Map tài liệu, module, cấu hình và dữ liệu đối chiếu ở trên. |
| G2 Baseline | PASS | Baseline mới và hồi quy tái hiện có số pass, skip và warning. |
| G3 Code quality | PASS | Ruff, format, mypy, OpenAPI và diff check. |
| G4 Application | PASS | Unit, storage, Syslog và processor integration trên project riêng. |
| G5 Infrastructure | PASS | Trong Docker Desktop Linux. Cold-start, migration, ports, health và processor restart count đã kiểm tra. |
| G6 Grafana | PASS | Trong stack test. Provisioning, datasource health, LogQL/SQL, bộ lọc và dashboard có dữ liệu. |
| G7 End-to-end | PASS | Trong stack test. Collector TCP/UDP, raw spool, catalog/Loki, incident PostgreSQL, restart/replay và DLQ. |
| G8 GNS3/OSPF | BLOCKED | Phần fixture đạt. Cần xác nhận R1–R2, adjacency, IP nguồn và cửa sổ chạy scenario live. |
| G9 Security/operations | BLOCKED | Quyền reader và kiểm tra pin Python đạt trong test. Grafana, PostgreSQL và rsyslog vẫn có advisory critical theo package. Cần xử lý image/đánh giá phạm vi ảnh hưởng, xác minh backup/restore, disk retention, binding và quyền runtime tại VM đích. |
| G10 Final acceptance | BLOCKED | Cần nghiệm thu trên Ubuntu và GNS3 được operator chỉ định. |

### Kết quả quét image

Các dòng SARIF đếm advisory duy nhất trong phạm vi critical/high. Docker Scout quét image public và trả mã 2 khi có kết quả. Các kết quả là khớp advisory theo thành phần, cần đánh giá cấu hình và phạm vi ảnh hưởng tại đích trước khi phát hành.

| Image | Critical | High | Ghi chú |
| --- | ---: | ---: | --- |
| Grafana 13.3.0 | 4 | 39 | Baseline, một advisory có thể ảnh hưởng nhiều package |
| Grafana 13.3.4 | 1 | 27 | Bản vá được pin bằng digest; advisory critical còn lại thuộc zlib của image |
| Loki 3.7.0 | 13 | 51 | Baseline |
| Loki 3.7.11 | 0 | 3 | Bản vá được pin bằng digest |
| PostgreSQL 17.12 local | 6 | 63 | Image đã dùng trong kiểm thử |
| PostgreSQL 17.12 registry cập nhật 19/12 | 6 | 57 | Cùng nhóm advisory critical |
| rsyslog 2026-04 | 1 | 5 | Image đã dùng trong kiểm thử |
| rsyslog 2026-10 | 1 | 3 | Cùng advisory critical |

SARIF được lưu trong `artifacts/repository-audit-024e21d/`. Với hai stack cùng khởi động trong lúc Docker Scout index image, Docker báo probe processor vượt timeout 5 giây. Heartbeat SQLite và `python -m app.processor.healthcheck` vẫn đạt. Các container báo healthy sau khi tải index giảm và Compose readiness được kiểm tra lại.

### Số đo ngắn trên workstation

| Mode | Tốc độ đặt, events/s | Gửi/nhận/parse | Batch parse, events/s | p95, ms |
| --- | ---: | --- | ---: | ---: |
| Local | 100 | 100/100/100 | 34,8 | 2.822,3 |
| Local | 500 | 500/500/500 | 38,8 | 12.616,9 |
| Local | 1.000 | 1.000/1.000/1.000 | 42,6 | 22.288,6 |
| Compose | 25 | 25/25/25 | 5,6 | 5.719,9 |
| Compose | 50 | 50/50/50 | 4,6 | 11.599,9 |
| Compose | 100 | 100/100/100 | 60,7 | 2.801,7 |

Mỗi mức chạy một giây, một lần, trong phiên audit có workload khác. Cả hai mode có 0 thất lạc và 0 lỗi parse trong mẫu. Compose với image baseline có peak tổng RAM container khoảng 713 MiB và peak tổng CPU mẫu 193,51% theo đơn vị một logical core. p95 đo đến parse/correlation batch của runner. File `results.csv`, `resource_samples.csv` và `manifest.json` được lưu trong `artifacts/repository-audit-024e21d/`. Độ trễ Grafana, PostgreSQL và Telegram tại Ubuntu vẫn cần đo theo [mục tiêu performance](performance.md#tiêu-chí-acceptance-cho-ubuntu).

## Triển khai tại môi trường đích

1. Xác nhận Ubuntu VM, disk/RAM, Docker Engine và Compose v2 trở lên, thời gian máy, port và project name. Với nâng cấp, giữ tên project và volume. Chụp backup PostgreSQL và snapshot nhất quán theo [checklist](ubuntu-deployment-checklist.md).
2. Tạo `.env` đã bảo vệ từ `.env.example` khi chưa có file. Điền password PostgreSQL/Grafana duy nhất, `SESSION_SECRET` và `ADMIN_PASSWORD_HASH` tạo qua `python -m app.password_hash`. Giữ bind loopback cho giao diện quản trị. Xác nhận IP NIC lab trước khi đặt `SYSLOG_BIND_HOST`. [Biến triển khai](deployment.md#cấu-hình-môi-trường)
3. Khởi động bằng các lệnh dưới đây từ checkout đã review. `docker compose stop dashboard` ở checkout cũ là bước nâng cấp riêng từ revision còn dashboard cũ khi trùng cổng API.

```bash
docker compose --env-file .env --profile '*' config --quiet
docker compose --env-file .env up -d --build --wait --wait-timeout 180
docker compose ps --all
docker compose exec -T processor python -m app.processor.healthcheck
docker compose exec -T postgres sh -c 'psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Atc "SELECT version FROM schema_migrations ORDER BY version"'
python -m scripts.verify_deployment
```

4. Kiểm tra đủ `001`–`010`. Đăng nhập API và yêu cầu `GET /api/v1/storage/health`. Tạo role chỉ đọc và cấu hình datasource PostgreSQL. Mở Grafana ở `http://127.0.0.1:3000` trên host hoặc qua đường quản trị đã duyệt. Xác nhận cả hai datasource và dashboard có dữ liệu. [Cấu hình Grafana](grafana-integration.md)
5. Chạy ba marker integration trên **project test riêng** theo [Testing runbook](testing.md#docker-integration). Trên Ubuntu đích, đọc danh sách OSPF neighbor ở cả hai đầu và xác nhận UDP/5514 tới collector qua NIC lab. Chạy các kịch bản healthy, Down/Full, restart/replay và interface flapping trong cửa sổ thay đổi đã duyệt. Ghi UTC, incident ID, số evidence và kết quả từng kịch bản. [Minh chứng live](evidence/gns3-validation/README.md)
6. Khi lỗi, đối chiếu service health, trạng thái `/ready`, heartbeat, quyền volume Loki và migration checksums. Khi rollback, dừng service mới, giữ volume, dùng checkout cũ đã diễn tập trên bản restore thử và dựng UI/API cũ theo hướng dẫn tương ứng. [Rollback](deployment.md#rollback-principle)

## Bàn giao Git và dữ liệu test

HEAD và index giữ nguyên. Working tree có 27 tệp tracked đã chỉnh sửa và hai tệp mới (`docs/repository-audit.md`, `scripts/verify_deployment.py`). CI mới đã qua kiểm tra cú pháp Bash và lựa chọn test cục bộ. Kết quả GitHub Actions của bản này sẽ có sau khi thay đổi được xuất bản. Thư mục GNS3, OpenAPI snapshot và migration SQL giữ nguyên. Dừng các project audit bằng `docker compose stop --timeout 10`, giữ lại volume test và Docker Engine đang chạy.

Commit đề xuất `fix: harden Grafana-only startup and verify the syslog pipeline`.
