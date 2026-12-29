# Graduation project demonstration runbook

Mục tiêu: demo 8–10 phút, dùng số đo thật và không gửi Telegram ngoài ý muốn.

## Chuẩn bị

1. Xác nhận hardware/run ID và dùng `.env` cục bộ không chia sẻ.
2. `docker compose config --quiet`.
3. Start `rsyslog`; chỉ start PostgreSQL/Loki/Grafana/Dashboard nếu cần phần UI.
4. Không bật profile notifications trong benchmark demo.
5. Chạy warm-up 100/s trong 1 giây và bỏ kết quả warm-up khỏi báo cáo.

## Kịch bản

```bash
python -m app.benchmark \
  --mode compose \
  --rates 100 500 1000 \
  --duration 10 \
  --repetitions 3 \
  --run-id demo-YYYYMMDD
```

Trình bày theo thứ tự:

1. `manifest.json`: môi trường và tham số tái lập.
2. `results.csv`: generated → received → processed, không chỉ throughput đẹp nhất.
3. `throughput.svg`: target so với receive và processing.
4. `latency.svg`: nhấn mạnh basis là batch upper bound.
5. `quality.svg`: loss và parse failure.
6. `cpu.svg`/`memory.svg`: giới hạn VM 2 vCPU, khoảng 5,3 GiB RAM.
7. `aggregation.svg`: một alert nhưng toàn bộ raw trace còn giữ.

## Điều phải nói rõ trước hội đồng

- Windows local preflight không phải kết quả Ubuntu/GNS3.
- Ingress nhanh không có nghĩa processor theo kịp; drain/backlog phải được báo.
- Raw spool là evidence; benchmark không xóa volume để làm số liệu “sạch”.
- Loki/PostgreSQL/Grafana contention chỉ được kết luận khi Compose mode đã chạy thật.
- Nếu run fail hoặc Docker/GNS3 không có, trình bày `NOT_RUN` và nguyên nhân.

## Minh họa RouterOS thật trong lab N4.2

Phiên live ngày 29/12/2026 đã xác minh một audit RouterOS thật từ mỗi router, loại `configuration_change`, severity `low`. Mở [Dashboard](http://127.0.0.1:18000/events) hoặc [Grafana KPI](http://127.0.0.1:13000/d/network-event-kpis), chọn 03:50:15–03:50:40 UTC, lọc từng IP `192.168.10.1` và `192.168.20.1`. Kỳ vọng lần lượt một sự kiện `5c5df509…` và một sự kiện `a5500225…`. Hai audit đã được đối chiếu qua collector, receipt, PostgreSQL, Loki, Dashboard và Grafana, với cleanup đúng ID của các rule được phép thử. Kết quả console do người vận hành cung cấp xác nhận cả hai prefix test có count `0` và cấu hình remote Syslog đúng thông số lab.

Dùng dữ liệu đã ghi khi demo benchmark. Để tái hiện audit thật, thực hiện riêng theo [kịch bản 12 phút và 28 phút](handoff/DEMO_A_Z_VI.md) với đúng console, observer, prefix duy nhất và phê duyệt trước. [Bằng chứng RouterOS](evidence/gns3-validation/2026-12-29-routeros-transport.md)

## Kết thúc

Giữ nguyên sáu container của lab live sau buổi trình bày. Nếu đã chạy benchmark trong một project Compose thử nghiệm riêng, xác nhận tên project đó trước khi dừng rsyslog của project thử nghiệm.

```bash
docker compose --project-name "$demo_project" stop rsyslog
```

Giữ lại dữ liệu CSV và bằng chứng đã lọc. Các thao tác bảo trì lab live theo [quy trình riêng](handoff/DEMO_A_Z_VI.md#10-dừng-an-toàn-sau-buổi-demo).
