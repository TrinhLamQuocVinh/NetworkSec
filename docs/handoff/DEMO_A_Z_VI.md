# Kịch bản demo NetworkSec-N4.2 từ A đến Z

Phiên nghiệm thu ngày 29/12/2026. Phiên bản triển khai trên Ubuntu là `8d55e1d6c112b1bee97e325614d9a61c6257134c`. Múi giờ trình bày Grafana là UTC. Kiến trúc, số lượng container và dữ liệu mẫu trong tài liệu này bám theo lab đã kiểm tra.

## 1. Mục tiêu và kiến trúc

Trình bày cách một bản tin từ thiết bị mạng trở thành sự kiện chuẩn hóa, cách đối chiếu bằng một mã sự kiện, và cách biết sự kiện đã đi tới Grafana. Dùng lab `NetworkSec-N4.2`, ID `9daf8d86-4bd1-4bd0-8898-a125e3eac128`, gồm 10 node và 10 liên kết. Hai RouterOS dùng OSPF để nối hai LAN. pfSense thực thi chính sách tường lửa hiện có. Ubuntu thu Syslog tại `192.168.10.100:5514` qua TCP và UDP.

```mermaid
flowchart LR
  A["Router-1 / Router-2 / pfSense"] -->|"Syslog"| B["rsyslog trên Ubuntu"]
  B --> C["Raw spool và JSON envelope"]
  C --> D["Processor và SQLite checkpoint"]
  D --> E["PostgreSQL<br/>catalog, cảnh báo và lịch sử"]
  D --> F["Loki<br/>sự kiện chuẩn hóa"]
  E --> G["Grafana và Dashboard"]
  F --> G
```

| Thành phần | Địa chỉ đã xác minh | Vai trò |
| --- | --- | --- |
| PC1, PC3 | `192.168.10.11`, `192.168.20.13` | Kiểm tra nội LAN và liên LAN |
| Router-1, Router-2 | `192.168.10.1`, `192.168.20.1` | Gateway hai LAN và nguồn Syslog RouterOS |
| pfSense | LAN `10.0.1.1`, OPT1 `10.0.2.1` | Kiểm chứng luồng HTTPS cho phép và TCP bị chặn |
| Ubuntu trên VMware | `192.168.10.100` nhánh lab, `192.168.3.133` nhánh quản trị | Sáu dịch vụ backend |
| GNS3 trên VMware | `192.168.121.128` | Compute chạy các node mô phỏng |

## 2. Khởi động nguội GNS3 và VMware

**Windows PowerShell của tài khoản sở hữu VMware.** Chạy đoạn sau từ checkout chính NetworkSec trên máy Windows của lab khi guest đã được tắt đúng quy trình. Nếu lab đang chạy, dùng cùng lệnh để kiểm tra trạng thái hiện hành.

```powershell
Set-Location -LiteralPath 'C:\Users\ADMIN\Desktop\NetworkSec'
$vmrun = 'C:\Program Files (x86)\VMware\VMware Workstation\vmrun.exe'
$project = Join-Path $env:USERPROFILE 'GNS3/projects/NetworkSec-N4.2/NetworkSec-N4.2.gns3'
& $vmrun -T ws list
.\infrastructure\gns3\Start-LabProject.ps1 `
  -ProjectFile $project `
  -Gns3Vmx 'D:\Vmware\GNS3 VM\GNS3 VM.vmx' `
  -VmrunPath $vmrun `
  -Gns3ServerPath 'D:\GNS3\gns3server.exe'
$base = 'http://127.0.0.1:3080/v2'
$id = '9daf8d86-4bd1-4bd0-8898-a125e3eac128'
Invoke-RestMethod "$base/computes" | Format-Table compute_id,connected,host
Invoke-RestMethod "$base/projects/$id/nodes" | Format-Table name,status
@(Invoke-RestMethod "$base/projects/$id/links").Count
& $vmrun -T ws list
```

Khi compute `vm` kết nối, dùng thao tác Start cho các node đang tắt trong **project đã đăng ký**. Node `Ubuntu64-bit-1` sẽ khởi động guest Ubuntu từ chính topology này. Kết quả kỳ vọng gồm hai compute connected, hai guest đang chạy, 10 node started và 10 liên kết. Ngày 29/12 đã quan sát quá trình từ cả hai guest tắt tới trạng thái này. Chờ RouterOS khởi động và hội tụ trước khi ping liên LAN.

## 3. Tạo hoặc kiểm tra SSH tunnel

**Windows PowerShell.** Kiểm tra master còn sống trước khi mở phiên mới.

```powershell
$ssh = 'C:/Program Files/Git/usr/bin/ssh.exe'
$u = Read-Host 'Duong dan control socket Ubuntu cua phien native'
$g = Read-Host 'Duong dan control socket GNS3 cua phien native'
& $ssh -S $u -O check ubuntu@192.168.3.133
& $ssh -S $g -O check gns3@192.168.121.128
& $ssh -T -S $u -O proxy ubuntu@192.168.3.133 'hostname'
```

Nếu cần master mới, dùng hai cửa sổ riêng, chọn tên socket mới khi đường dẫn cũ còn tồn tại, giữ nguyên xác minh khóa host và đăng nhập tại cửa sổ native.

```powershell
# Cửa sổ Ubuntu. Đặt lại $ssh và $u trong cửa sổ này.
& $ssh -M -S $u -N -o StrictHostKeyChecking=yes -o ExitOnForwardFailure=yes `
  -L 127.0.0.1:18000:127.0.0.1:8000 `
  -L 127.0.0.1:13000:127.0.0.1:3000 `
  -L 127.0.0.1:13100:127.0.0.1:3100 `
  -L 127.0.0.1:18443:10.0.1.1:443 `
  -L 127.0.0.1:15514:192.168.10.100:5514 `
  -L 127.0.0.1:15432:127.0.0.1:5432 ubuntu@192.168.3.133

# Cửa sổ GNS3. Đặt lại $ssh và $g trong cửa sổ này.
& $ssh -M -S $g -N -o StrictHostKeyChecking=yes gns3@192.168.121.128
```

Các socket trả về `Master running`. Dashboard, Grafana và Loki được kiểm tra nhanh từ Windows bằng các endpoint dưới đây. Dùng phiên tin cậy và tên chứng chỉ đã biết khi mở pfSense. UDP từ thiết bị đi thẳng tới collector qua LAN.

```powershell
curl.exe -fsS http://127.0.0.1:18000/health
curl.exe -fsS http://127.0.0.1:13000/api/health
curl.exe -fsS http://127.0.0.1:13100/ready
```

## 4. Kiểm tra backend hiện hành

**Ubuntu Bash, qua SSH native.** Dùng worktree và môi trường của bản chạy đã xác minh. Cất thông tin đăng nhập bên trong phiên thao tác.

```bash
release_root="$HOME/.local/state/networksec/releases/run-8d55e1d6c112-erqKemSa"
src="$release_root/source"
export NETWORKSEC_APP_IMAGE=network-event-management:release-8d55e1d6c112
export NETWORKSEC_PROCESSOR_IMAGE="$NETWORKSEC_APP_IMAGE"
dc=(docker compose --project-name network-event-management --project-directory "$src" --env-file "$release_root/release.env" --file "$src/compose.yaml")
git -C "$src" rev-parse HEAD
"${dc[@]}" ps --format '{{.Service}} | {{.State}} | {{.Health}}'
"${dc[@]}" port --protocol tcp rsyslog 5514
"${dc[@]}" port --protocol udp rsyslog 5514
"${dc[@]}" exec -T processor python -m app.processor.healthcheck </dev/null
"${dc[@]}" exec -T processor python - < "$release_root/capture-processor.py"
```

Sáu dịch vụ healthy, collector trả `192.168.10.100:5514` cho cả hai giao thức, và heartbeat thành công. Lệnh checkpoint trả inode, offset, điểm cuối spool và số receipt. Nếu phiên bảo trì trước đã dừng container, chạy `"${dc[@]}" start postgres loki rsyslog dashboard processor grafana` để bật lại chính các container đã có, rồi lặp lại phần health.

## 5. Kết nối mạng và tạo lưu lượng thật

**Console VPCS trong GNS3.** PC1 chạy hai lệnh đầu. PC3 chạy lệnh thứ ba. Kỳ vọng nhận đủ hai phản hồi cho mỗi lệnh.

```text
PC1> ping 192.168.10.100 -c 2
PC1> ping 192.168.20.13 -c 2
PC3> ping 192.168.10.100 -c 2
```

**Ubuntu Bash.** Kiểm tra luồng được phép qua pfSense bằng HTTPS từ nhánh LAN. Dùng chứng chỉ công khai đã được đối chiếu từ phiên quản trị tin cậy, tại đường dẫn do người vận hành đặt trong `PFSENSE_PUBLIC_CERT`.

```bash
test -r "$PFSENSE_PUBLIC_CERT"
curl --max-time 6 --head --cacert "$PFSENSE_PUBLIC_CERT" \
  --resolve pfSense-6b2d0c0e27cb5:443:10.0.1.1 \
  https://pfSense-6b2d0c0e27cb5/
```

Luồng nghiệm thu từ Ubuntu qua cổng nguồn 49129 nhận HTTP 200. Sự kiện pass tương ứng chưa được thấy trong phạm vi đối chiếu và parser pfSense hiện xử lý block IPv4 có các trường cổng phù hợp.

**Console PC3 trong GNS3.** Gửi đúng một TCP SYN tới cổng HTTPS trên OPT1 của pfSense. Chọn cổng nguồn chưa dùng khi lặp lần khác.

```text
PC3> ping 10.0.2.1 -3 -c 1 -s 49128 -p 443 -f S
```

Kỳ vọng timeout ở PC3 và một block từ pfSense `em2`, với tuple `192.168.20.13:49128 → 10.0.2.1:443`. Mẫu ngày 29/12 có mã `91a2a28489f8b3cc2cd8df1d1c6d5921639460371f583b17bc0799380d3cd508`, thời gian thiết bị 03:18:56 UTC và thời gian thu 03:19:37.765 UTC. Probe ICMP cùng hướng được ghi nhận ở spool, sau đó phân loại dead letter do giao diện parser hiện yêu cầu trường cổng. Chọn TCP cho phần chuẩn hóa trong demo.

**Console RouterOS đã xác thực.** Nếu người vận hành muốn kiểm tra đường Syslog đang mở, tạo một chuỗi duy nhất theo giờ UTC trên mỗi thiết bị. Các lệnh này chỉ ghi một bản tin thông tin.

```routeros
:log info "N42-DEMO-R1-<HHMMSSZ>"
:log info "N42-DEMO-R2-<HHMMSSZ>"
```

Chỉ chạy lệnh có nhãn tương ứng trên từng router. Ngày 29/12, Router-1 gửi `N42-POST-8D55-R1-0313Z` từ `192.168.10.1` lúc 03:29:40.092656 UTC và Router-2 gửi `N42-POST-8D55-R2-0313Z` từ `192.168.20.1` lúc 03:29:49.216037 UTC theo thời gian thu. Mỗi marker có một bản ghi raw, một envelope và một dead letter `parse_unknown:unsupported_format`. Trình bày kết quả này như bằng chứng vận chuyển Syslog. Hai marker không mang timestamp thiết bị trên đường truyền.

**Quan sát chỉ đọc tại console RouterOS đã đăng nhập.** Dùng marker tương ứng để xem bản ghi đã có. Dừng theo dõi OSPF bằng Ctrl+C.

```routeros
/system/logging/action/print detail where name="remote"
/log/print where message="N42-POST-8D55-R1-0313Z"
/log/print follow-only where topics~"ospf"
```

Dùng `N42-POST-8D55-R2-0313Z` trên Router-2. Hai marker `script,info` chỉ kiểm tra Syslog. Phần chuẩn hóa sau đây dùng hai audit thật mới trong cùng phiên 29/12. Hai audit ngày 28/12, mã `3aa55f19…` và `c56b97dd…`, vẫn còn trong các kho dữ liệu để đối chiếu. [Bằng chứng RouterOS và định dạng hỗ trợ](../evidence/gns3-validation/2026-12-29-routeros-transport.md)

### Tái hiện sự kiện audit RouterOS đã nghiệm thu

Trong buổi trình bày mặc định, mở hai mã đã ghi sẵn. Chỉ tạo mẫu mới khi người vận hành phê duyệt rõ việc thêm và xóa đúng một rule logging bị vô hiệu hóa trên mỗi router. Giữ nguyên hành động remote, phiên bản backend, VLAN và OSPF. Trước khi thêm, xác nhận observer trên Ubuntu đang chạy, chọn prefix mới riêng cho mỗi router, chạy `/system/logging/print count-only where prefix="<PREFIX>"` trong chính console của router và yêu cầu kết quả `0`.

**Console GNS3 của Router-1 hoặc Router-2 đã xác thực, chỉ sau khi được phê duyệt.** Thay `<PREFIX>` bằng prefix mới dành cho đúng router. Thực hiện mỗi lệnh thêm một lần, rồi xác minh audit gốc ở console.

```routeros
/system/logging/add action=memory disabled=yes prefix="<PREFIX>" topics=info
/log/print count-only where message~"<PREFIX>"
/system/logging/print detail where prefix="<PREFIX>"
```

Kỳ vọng một audit native bắt đầu bằng `system,info log rule added by console:` và một rule đúng prefix có cờ disabled, không tham gia xử lý log. Collector phải nhận đúng IP nguồn. Từ offset receipt, tra một hàng PostgreSQL, một dòng Loki và một dòng KPI. Event là `configuration_change`, severity `low`, category `configuration`, action `configured`; timestamp dùng thời điểm thu UTC. Rule correlation có thể mở một cảnh báo nội bộ mức medium. Sau khi quan sát audit, dùng đúng lệnh cleanup theo prefix, action và cờ disabled, rồi yêu cầu count bằng 0. Xác nhận native do người vận hành cung cấp cho thấy cả hai prefix có count `0`. Hai router chạy `7.24.6 (long-term)` và gửi Syslog UDP theo cấu hình remote hiện có. [Bằng chứng và kiểm tra cleanup chỉ đọc](../evidence/gns3-validation/2026-12-29-routeros-transport.md#native-cleanup-recheck). Tệp kế hoạch đã duyệt `routeros-followup/ROUTEROS_AUDIT_APPROVAL_PLAN.md` nằm trong [bộ artifact cục bộ](../evidence/gns3-validation/2026-12-29-deployment-acceptance.md#local-artifact-index).

| Router | Thời gian thu UTC ngày 29/12 | Mã sự kiện đã kiểm chứng |
| --- | --- | --- |
| Router-1 `192.168.10.1` | 03:50:25.302964 | `5c5df509f01b656276d839dbf5e11335cdbebae8761ce1c1b0c4f024eb02dded` |
| Router-2 `192.168.20.1` | 03:50:31.365345 | `a550022558d0aaa533e57baa73857036669ef54d14e9e0f5b1be6142b87ee94a` |

Mở [Dashboard](http://127.0.0.1:18000/events) và tra từng mã cùng thời gian sự kiện, hoặc mở [Grafana KPI](http://127.0.0.1:13000/d/network-event-kpis) tại khoảng 03:50:15–03:50:40 UTC, lọc từng IP router, `configuration` và `low`. Kỳ vọng mỗi bộ lọc trả một audit đã chuẩn hóa. [Bốn ảnh kiểm chứng theo từng ID](../evidence/gns3-validation/2026-12-29-deployment-acceptance.md#local-artifact-index) nằm trong thư mục artifact cục bộ.

## 6. Đối chiếu từ collector tới Grafana

**Ubuntu Bash.** Dùng mẫu mã đầy đủ từ probe TCP. Các truy vấn dưới đây chỉ đọc và chỉ trả metadata sự kiện.

```bash
id=91a2a28489f8b3cc2cd8df1d1c6d5921639460371f583b17bc0799380d3cd508
"${dc[@]}" exec -T processor python -c 'import sqlite3,sys; d=sqlite3.connect("file:/app/processor-state/processor-state.db?mode=ro",uri=True); print(d.execute("SELECT event_id,start_offset,end_offset FROM processor_event_receipts WHERE event_id=?",(sys.argv[1],)).fetchall())' "$id"
"${dc[@]}" exec -T postgres sh -c 'exec psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' <<'SQL'
BEGIN READ ONLY;
SELECT event_id,event_timestamp,received_at,device_name,vendor,severity,event_type FROM event_catalog
WHERE event_id='91a2a28489f8b3cc2cd8df1d1c6d5921639460371f583b17bc0799380d3cd508';
SET LOCAL ROLE networksec_kpi;
SELECT count(*) FROM kpi_event_facts
WHERE event_id='91a2a28489f8b3cc2cd8df1d1c6d5921639460371f583b17bc0799380d3cd508';
COMMIT;
SQL
curl -fsSG 'http://127.0.0.1:3100/loki/api/v1/query_range' \
  --data-urlencode "query={job=\"network-events\"} | json | event_id=\"$id\"" \
  --data-urlencode 'start=2026-12-29T03:18:54Z' --data-urlencode 'end=2026-12-29T03:19:00Z' \
  --data-urlencode 'limit=20' |
  python3 -c 'import json,sys; d=json.load(sys.stdin); print("Loki matches",sum(len(s["values"]) for s in d["data"]["result"]))'
```

Kỳ vọng một receipt, một hàng PostgreSQL, một dòng KPI và một dòng Loki. Trình bày offset như địa chỉ đối chiếu trong spool. Với marker TCP/UDP tổng hợp đã gửi lúc 03:17:15 UTC, dùng các mã bắt đầu `8c661c53` và `596d72dd`. Hai mã này mô phỏng trạng thái OSPF trung gian và có một bản ghi trong mỗi nơi lưu trữ. Gọi đúng tên dữ liệu tổng hợp khi trình bày.

## 7. Dashboard và phát hiện

| Mục trình bày | Điều cần chỉ ra |
| --- | --- |
| [NetworkSec Dashboard](http://127.0.0.1:18000/) | Đăng nhập native. Kiểm tra [storage health](http://127.0.0.1:18000/api/v1/storage/health) trả `status=ok`, `loki=ready`, `postgres=ready`. |
| [Network Event Operations](http://127.0.0.1:13000/d/network-event-operations) | Chọn UTC, khoảng 03:18:54–03:19:00 ngày 29/12, `acl_deny` và device `10.0.1.1`. Device regex lọc panel log. Hai panel tổng hợp dùng bộ lọc severity và event type. |
| [Network Event KPIs](http://127.0.0.1:13000/d/network-event-kpis) | Chọn device `10.0.1.1`, severity `medium`; so sánh event time với ingestion time. Dùng cửa sổ ngày 28/12 từ 07:06:32 đến 07:09:04 UTC nếu cần đối chiếu nhóm lịch sử 90 mã. |
| [Incident Operations](http://127.0.0.1:13000/d/network-incident-operations) | Nhập incident mới `cfddf2a9ac1b6de4c16d76eda4789d7b2f87a6b14a54cee404ab3c184821cf88`. Dùng 03:15–03:20 UTC ngày 29/12. Quan sát lịch sử mở `new` lúc 03:15:49 UTC, nguồn `system`. Bảng có liên kết tới bộ lọc incident. |
| [OSPF Observability](http://127.0.0.1:13000/d/network-ospf-observability) | Hiển thị timeline và phân bố quan sát. Giải thích trạng thái trung gian tổng hợp và để trạng thái lịch sử nguyên như được quan sát. |

Từ checkout chính, mở bộ bằng chứng tại `artifacts\deployment-2026-12-29`. Demo và bước đối chiếu checksum dùng các tệp trong manifest. Thư mục `tests/pytest-fast-native/` chứa 94 liên kết tuyệt đối từ lần chạy pytest trước. Hãy dùng thư mục kiểm thử tạm mới khi chạy validation.

Ảnh nghiệm thu sau cutover nằm trong thư mục `grafana/` của [bộ artifact cục bộ](../evidence/gns3-validation/2026-12-29-deployment-acceptance.md#local-artifact-index). Mở `network-event-operations.png`, `network-event-kpis.png`, `network-incident-operations.png`, `network-ospf-observability.png` và `network-event-kpis-empty.png` khi cần minh họa theo thứ tự.

Cả hai datasource đạt health OK. Bốn dashboard và 21 truy vấn panel đã trả kết quả HTTP 200. Khi trình bày cảnh báo `repeated-firewall-denies`, chỉ nêu lần mở và bằng chứng liên kết đã quan sát. OSPF recovery và gửi thông báo bên ngoài là kịch bản riêng.

## 8. Dữ liệu, backup và khôi phục

**Ubuntu Bash.** Trình bày đường dẫn backup và phép kiểm tra chỉ đọc. Báo cáo ghi nhận 11.310 mã sự kiện trùng giữa PostgreSQL đã phục hồi và receipt tại checkpoint backup, cùng một phép phục hồi Loki có truy vấn lại thành công. Bộ thứ hai được xác thực trên ổ `D:\NetworkSecBackups` của Windows với ACL chỉ chủ sở hữu. Tệp môi trường, thông tin xác thực và nội dung raw được lưu trong khu vực bảo vệ.

```bash
b="$HOME/.local/state/networksec/releases/predeploy-main-20261229T025735Z-s4trPpax"
(cd "$b" && sha256sum -c --quiet SHA256SUMS)
"$b/rollback.sh" --check
```

Chỉ chạy `"$b/rollback.sh" --apply` khi điều kiện rollback được xác nhận trong cửa sổ bảo trì. Wrapper phục hồi Dashboard, processor và Grafana theo ảnh trước triển khai với nguyên các volume đang sử dụng. Dùng bản sao cô lập trước khi khôi phục dữ liệu lưu trữ. [Biên bản và checksum backup](../evidence/gns3-validation/2026-12-29-deployment-acceptance.md#backup-and-rollback)

## 9. Xử lý trục trặc và phương án dự phòng

| Dấu hiệu | Thao tác |
| --- | --- |
| Compute `vm` chưa kết nối | Kiểm tra `vmrun list`, đợi VMware Tools và chạy launcher cho đúng project ID. Giữ nguyên VMX, đĩa và adapter. |
| Không thấy Dashboard hoặc Grafana qua Windows | Kiểm tra hai SSH master, bind loopback và health từ Ubuntu. Mở lại master bằng xác thực native nếu socket cũ đã hết hiệu lực. |
| PC3 ping thất bại ngay khi boot | Chờ RouterOS sẵn sàng, kiểm tra gateway rồi kiểm tra lại chéo LAN. Một timeout tới OPT1 trong bài demo deny là kết quả mong đợi, xác nhận bằng sự kiện firewall tương ứng. |
| Chưa thấy marker | Xác nhận bản tin trong console, rồi đối chiếu IP nguồn, thời gian thu UTC, raw spool, envelope và dead letter. Marker unsupported vẫn đạt tiêu chí vận chuyển. Dùng mẫu audit lịch sử ghi rõ ngày giờ cho phần chuẩn hóa. |
| Grafana hiển thị rỗng | Kiểm tra UTC, khoảng thời gian, event type, severity, biến device và cả hai datasource. Dùng timestamp của thiết bị cho truy vấn Loki và bộ lọc thời gian sự kiện. |
| Dịch vụ lỗi sau triển khai | Giữ bằng chứng, xác nhận điều kiện và dùng wrapper rollback từ backup đã kiểm tra. |

## 10. Dừng an toàn sau buổi demo

Việc dừng lab thực hiện trong cửa sổ được người vận hành cho phép. Ngừng phát lưu lượng thử nghiệm. Dừng nguồn log bằng shutdown thiết bị theo quy trình của từng appliance, rồi xem checkpoint và spool cho tới khi processor bắt kịp. Khi cần dừng backend, trên Ubuntu dùng `"${dc[@]}" stop --timeout 30` sau khi drain. Shutdown Ubuntu theo quy trình bình thường, đóng project đã đăng ký và xác minh `vmrun -T ws list` trước khi kết thúc VMware hoặc Windows. Giữ named volumes, checkpoint, spool và backup để phục vụ lần khởi động tiếp theo. Lab được để chạy sau nghiệm thu ngày 29/12.

## 11. Kịch bản thuyết trình

### Bản ngắn, 12 phút

| Phút | Thao tác và lời thoại |
| --- | --- |
| 0–2 | Chiếu topology đang chạy. “Hai router nối hai LAN bằng OSPF. pfSense thực thi chính sách. Ubuntu nhận Syslog qua TCP và UDP trên cổng 5514.” |
| 2–4 | Mở các health endpoint và ping PC1 ↔ PC3. “Quản trị đi qua tunnel loopback, còn thiết bị gửi Syslog qua NIC lab.” |
| 4–7 | Mở mẫu TCP deny đã ghi và hai audit RouterOS mới ở Dashboard. “Marker xác thực đường truyền. Hai audit thật có mã sự kiện chuẩn hóa và một dòng KPI mỗi thiết bị.” |
| 7–10 | Mở Operations, KPIs và incident. “Cửa sổ này dùng UTC. Bản tin deny được chuẩn hóa mức medium. Incident ghi nguồn system và lần mở.” |
| 10–12 | Mở bằng chứng backup và kết luận. “Ứng dụng giữ checkpoint sau khi thay container, và backup đã được phục hồi thử trong môi trường cô lập.” |

### Bản kỹ thuật, 28 phút

| Phút | Thao tác và lời thoại |
| --- | --- |
| 0–4 | Đi từ VMware đến hai compute, project ID, VMnet và topology. Dùng bằng chứng cold-start đã ghi nếu lab đang chạy. “Launcher chỉ tiếp tục sau khi compute báo sẵn sàng.” |
| 4–7 | Trình bày cách tạo hai master và sáu forward. Kiểm tra endpoint, trạng thái container và hai protocol collector. |
| 7–11 | Ping cùng LAN và chéo LAN, so sánh HTTPS được phép và TCP bị chặn. Giải thích timeout cùng sự kiện log đã quan sát. |
| 11–16 | Đối chiếu audit mới của hai router từ bản ghi native đến collector, receipt, PostgreSQL, Loki, Dashboard và Grafana. Trình bày riêng probe TCP/UDP tổng hợp, luồng pfSense và hai marker vận chuyển. Chỉ tạo audit mới khi có phê duyệt và sẵn sàng cleanup. |
| 16–22 | Đi qua đủ bốn dashboard, thử device/severity/range, mở incident, rồi chuyển sang khoảng thời gian rỗng để minh họa trạng thái No data. |
| 22–25 | Chiếu bằng chứng mở cảnh báo, lịch sử hệ thống và số lượng thành viên. “Giữ nguyên adjacency trong buổi demo này. Recovery kỹ thuật có tiêu chí riêng.” |
| 25–28 | Giải thích backup đủ hai vị trí, kiểm tra SHA-256 và chế độ check của rollback. Kết thúc bằng thứ tự drain rồi shutdown nếu cửa sổ bảo trì đã được duyệt. |

[Kiến trúc triển khai](../deployment.md) · [Topology và địa chỉ](../../infrastructure/addressing.md) · [Biên bản triển khai](../evidence/gns3-validation/2026-12-29-deployment-acceptance.md)
