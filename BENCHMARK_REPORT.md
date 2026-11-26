# Benchmark & Observability Report — Day 14

> Copy file này thành `BENCHMARK_REPORT.md` trong repo của bạn và điền đầy đủ.
> Mọi con số phải lấy từ report JSON / CSV / screenshot thật, không ước lượng.

**Họ tên:** Trần Trung Kiên (2A202604014)
**Ngày chạy:** 2026-11-26
**Môi trường:** Windows 11 + WSL2 (Ubuntu 24.04, Python 3.12.3, Docker 29.9.3)

---

## 1. SLO của agent

| SLI | SLO | Lý do chọn ngưỡng này |
|---|---|---|
| p95 latency `/ask` | < 500 ms | Đảm bảo 95% request phản hồi dưới nửa giây khi chạy bình thường (latency cơ bản ~140–230ms) nhưng vẫn chịu được jitter nhẹ. |
| Error rate `/ask` | < 2.0 % | Chấp nhận lỗi upstream ngẫu nhiên mặc định (`MOCK_ERROR_RATE=0.01`, ~1%) mà không gây báo động giả. |
| Accuracy trên golden dataset | ≥ 80 % | Đảm bảo chất lượng trả lời đạt chuẩn tối thiểu và chặn merge nếu có regression. |

---

## 2. Benchmark hiệu năng (develop, `load_test.py`)

### 2.1 Concurrency vs latency (agent v2)

| Concurrency | RPS | p50 (ms) | p95 (ms) | p99 (ms) | Error rate | SLO |
|---|---|---|---|---|---|---|
| 1 | 3.96 | 191.8 | 225.6 | 1705.2 | 1.00% | PASS |
| 10 | 38.93 | 191.7 | 224.1 | 1707.1 | 1.33% | PASS |
| 50 | 124.53 | 206.4 | 301.0 | 1698.3 | 1.33% | PASS |
| 100 | 58.56 | 578.5 | 3075.5 | 3434.1 | 2.00% | FAIL |

**Nhận xét:** RPS có tăng tuyến tính theo concurrency không? Vì sao?

Không. Từ concurrency 1 → 10 → 50, RPS tăng gần tuyến tính (`3.96` → `38.93` → `124.53 req/s`) vì event loop xử lý I/O bất đồng bộ hiệu quả khi chưa chạm ngưỡng nghẽn. Tuy nhiên ở concurrency 100, RPS tụt mạnh xuống `58.56 req/s` và p95 vọt lên `3075.5 ms` (vi phạm SLO ≤ 500ms) do server 1 worker bị bão hòa hàng đợi/event loop và connection contention trên môi trường local.

### 2.2 Tail latency

| `MOCK_SLOW_RATE` | avg (ms) | p95 (ms) | p99 (ms) |
|---|---|---|---|
| 0 | 198.4 | 233.5 | 259.8 |
| 0.03 (mặc định) | 230.5 | 231.1 | 1694.3 |
| 0.1 | 360.8 | 1698.3 | 1714.7 |

**Nhận xét:** Chỉ số nào nhạy nhất với request chậm? Vì sao SLO không nên đặt theo average?

`p99` (và `p95` khi tỉ lệ slow vượt 5%) nhạy nhất với request chậm: chỉ với `MOCK_SLOW_RATE=0.03` (3%), `avg` chỉ tăng nhẹ từ `198.4 ms` lên `230.5 ms` (trông vẫn ổn), trong khi `p99` nhảy vọt từ `259.8 ms` lên `1694.3 ms`. Khi tăng lên `0.1` (10%), cả `p95` (`1698.3 ms`) và `p99` (`1714.7 ms`) đều lộ rõ tail latency trong khi `avg` mới ở mức `360.8 ms`. Vì vậy đặt SLO theo average sẽ che giấu trải nghiệm tệ của nhóm người dùng gặp tail latency.

---

## 3. Benchmark chất lượng (develop, `eval/run_eval.py`)

| Chỉ số | Agent v1 | Agent v2 | Agent v2 (sau khi sửa KB) |
|---|---|---|---|
| Accuracy | 4.3% (1/23) | 91.3% (21/23) | 100.0% (23/23) |
| Avg tokens / câu | 56.2 | 109.1 | 114.1 |
| Tổng cost (USD) | $0.000391 | $0.000762 | $0.000794 |
| Cost / câu đúng (USD) | $0.00039135 | $0.00003627 | $0.00003453 |
| Quality gate | FAIL | PASS | PASS |

**Những câu v2 trả lời sai ban đầu và cách bạn sửa:**

| ID | Keyword bị thiếu | Bạn đã sửa gì |
|---|---|---|
| `security-02` | `token`, `hết hạn`, `chữ ký` | Thêm entry `(["jwt", "api key", "xác thực"], ...)` vào `KNOWLEDGE_BASE` trong `utils/mock_llm.py` giải thích JWT là token có thời hạn và chữ ký số. |
| `scaling-03` | `cpu`, `memory`, `custom metrics` | Thêm entry `(["kubernetes", "hpa", "autoscaling"], ...)` vào `KNOWLEDGE_BASE` trong `utils/mock_llm.py` mô tả HPA scale theo CPU, memory và custom metrics. |

**Nhận xét về trade-off chất lượng / chi phí / latency giữa v1 và v2:**

Agent v2 bổ sung bước retrieval nên tốn nhiều token hơn (~`109.1–114.1` tokens/câu so với `56.2` ở v1), tổng chi phí cao hơn (`$0.000794` so với `$0.000391`) và p95 chậm hơn khoảng `30 ms` (`220.3 ms` vs `190.2 ms`). Đổi lại, accuracy tăng từ `4.3%` lên `100.0%`, kéo **cost / câu đúng** giảm hơn **11 lần** (`$0.00003453` so với `$0.00039135`). Trong CI/CD, `eval/run_eval.py` được dùng làm quality gate bằng exit code: chạy `python eval/run_eval.py --url http://localhost:8002 --min-accuracy 0.8 --baseline reports/eval_v2.json` — script trả `exit code 0` nếu đạt ngưỡng và không có regression, ngược lại trả `exit code 1` (ví dụ khi test v1 đối chiếu `eval_v2.json` bị 20 regression và trả `exit 1`) để chặn merge PR.

---

## 4. Observability stack (production)

### 4.1 Screenshot

- [ ] Dashboard Grafana khi đang có tải (thấy rõ Golden Signals)
- [ ] Một trace chậm trong Jaeger (thấy span nào chiếm thời gian)
- [ ] Một trace lỗi trong Jaeger (có event `exception`)
- [ ] Trang Alerts của Prometheus với ít nhất 1 alert đang **firing**

### 4.2 Thí nghiệm "phá hệ thống"

| # | Thay đổi | Alert nào firing | Thời gian từ lúc đổi → firing | Panel nào phản ánh rõ nhất |
|---|---|---|---|---|
| A | `MOCK_ERROR_RATE=0.2` | | | |
| B | `MOCK_SLOW_RATE=0.3` | | | |
| C | `LLM_MODEL=mock-llm-large` | | | |
| D | `docker pause` 1 instance | | | |
| E | `AGENT_VERSION=v1` | | | |

**Thí nghiệm E không làm alert nào firing. Bạn sẽ phát hiện loại sự cố này trong production bằng cách nào?**

...

### 4.3 Debug bằng trace

Chọn 1 trace chậm nhất bạn tìm được:

- `trace_id`: ...
- Tổng thời gian: ... ms
- Span chiếm nhiều thời gian nhất: ... (... ms, ...%)
- Dòng log tương ứng (grep theo `trace_id`):

```json

```

---

## 5. Benchmark scaling (production, Locust headless, 100 users, 2 phút)

| Số instance | RPS | p50 (ms) | p95 (ms) | p99 (ms) | Failures |
|---|---|---|---|---|---|
| 1 | | | | | |
| 3 | | | | | |

**Giải thích kết quả:** Scale có cải thiện p95 không? Nút thắt nằm ở đâu?

...

---

## 6. Kết luận

- 3 điều bạn học được về benchmark & observability:
  1. ...
  2. ...
  3. ...
- Nếu đưa agent này lên production thật, bạn sẽ thêm metric / alert nào nữa?

...
