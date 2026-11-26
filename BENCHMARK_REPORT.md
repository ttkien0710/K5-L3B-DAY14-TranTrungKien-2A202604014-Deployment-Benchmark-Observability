# Benchmark & Observability Report — Day 14

> Copy file này thành `BENCHMARK_REPORT.md` trong repo của bạn và điền đầy đủ.
> Mọi con số phải lấy từ report JSON / CSV / screenshot thật, không ước lượng.

**Họ tên:** Trần Trung Kiên - 2A202604014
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

- [x] Dashboard Grafana khi đang có tải (thấy rõ Golden Signals): [grafana-dashboard.png](screenshots/grafana-dashboard.png)
- [x] Một trace chậm trong Jaeger (thấy span nào chiếm thời gian): [jaeger-slow-trace.png](screenshots/jaeger-slow-trace.png)
- [x] Một trace lỗi trong Jaeger (có event `exception`): [jaeger-error-trace.png](screenshots/jaeger-error-trace.png)
- [x] Trang Alerts của Prometheus với ít nhất 1 alert đang **firing**: [prometheus-alert-firing.png](screenshots/prometheus-alert-firing.png) (cả `AgentHighErrorRate` và `AgentHighLatencyP95` cùng firing)

### 4.2 Thí nghiệm "phá hệ thống"

| # | Thay đổi | Alert nào firing | Thời gian từ lúc đổi → firing | Panel nào phản ánh rõ nhất |
|---|---|---|---|---|
| A | `MOCK_ERROR_RATE=0.2` | `AgentHighErrorRate` | `86s` (đo thực tế, `for: 1m`) | `Error rate` & `Requests/s theo status code` (503) |
| B | `MOCK_SLOW_RATE=0.3` | `AgentHighLatencyP95` | `148s` (đo thực tế, `for: 2m`) | `Latency /ask — p50 / p95 / p99` |
| C | `LLM_MODEL=mock-llm-large` | `LLMCostBurnRateHigh` (theo rule `alert_rules.yml`) | Chưa chạy riêng (`for: 2m`) | `Cost burn rate (USD/giờ)` & `LLM cost (1h)` |
| D | `docker pause` 1 instance | `AgentInstanceDown` (theo rule `alert_rules.yml`) | Chưa chạy riêng (`for: 30s`) | `Instances up` & `Requests/s theo instance` |
| E | `AGENT_VERSION=v1` | Không có | Không firing | `Retrieval hit ratio (agent v2)` & `Tokens/s` |

> Đã chạy unit test alert rules: `promtool test rules /p/alert_rules_test.yml` → `SUCCESS`.

**Thí nghiệm E không làm alert nào firing. Bạn sẽ phát hiện loại sự cố này trong production bằng cách nào?**

Các metric hạ tầng (CPU, RPS, error rate, latency) vẫn xanh khi chất lượng trả lời giảm (ví dụ dùng nhầm `v1` không có retrieval). Để phát hiện trong production cần: (1) chạy **eval quality gate** (`golden_dataset.jsonl`) tự động trong CI/CD trước khi deploy, (2) theo dõi **domain/quality metrics** như `Retrieval hit ratio` trên Grafana hoặc tỉ lệ fallback/empty context, và (3) kết hợp phản hồi người dùng (thumbs up/down) hoặc LLM-as-a-judge sampling trên traffic thật.

### 4.3 Debug bằng trace

Chọn 1 trace chậm nhất tìm được:

- `trace_id`: `659308d87aaa226bfdf33dcb037c7adf`
- Tổng thời gian: `1834.8 ms` (`1.8s` trên Jaeger)
- Span chiếm nhiều thời gian nhất: `chat mock-llm-small` (`1700 ms`, `92.7%`; `agent.retrieve_context` mất `75.6 ms`)
- Dòng log tương ứng (grep theo `trace_id`):

```json
{"ts": "2026-11-26T14:00:37.021427+00:00", "level": "INFO", "service": "observable-agent", "instance": "f583877e45a9", "event": "http_request", "trace_id": "659308d87aaa226bfdf33dcb037c7adf", "span_id": "2864af2ef259b352", "request_id": "36a239a0dec9", "method": "POST", "route": "/ask", "status": 200, "ms": 1834.8}
```

Trace lỗi mẫu (`trace_id`: `2ca94875bf97a33aa1509ff35bf1aec2`, `503`, `148 ms`, span lỗi `chat mock-llm-small` `98.8 ms`):

```json
{"ts": "2026-11-26T14:00:46.055933+00:00", "level": "INFO", "service": "observable-agent", "instance": "f583877e45a9", "event": "llm_error", "trace_id": "2ca94875bf97a33aa1509ff35bf1aec2", "span_id": "53dcf559685a2ee7", "request_id": "b9986a192745", "error": "Upstream LLM error: 503 Service Unavailable (mock)"}
```

---

## 5. Benchmark scaling (production, Locust headless, 100 users, 2 phút)

| Số instance | RPS | p50 (ms) | p95 (ms) | p99 (ms) | Failures |
|---|---|---|---|---|---|
| 1 | 63.80 | 190 | 280 | 1700 | 66 (0.85%) |
| 3 | 64.58 | 200 | 310 | 1700 | 76 (0.97%) |

**Giải thích kết quả:** Scale có cải thiện p95 không? Nút thắt nằm ở đâu?

Scale từ 1 lên 3 instance không làm cải thiện p95 (`280 ms` vs `310 ms`) và RPS giữ quanh ~`64 req/s`. Lý do là: (1) ở mức tải 100 users có `wait_time` 1–2s (~64 RPS), 1 instance FastAPI async đã đủ đáp ứng mà chưa nghẽn CPU, và (2) nút thắt latency nằm ở bước gọi **upstream LLM** (`chat mock-llm-small`, ~120ms + jitter và ~3% request slow +1500ms), nên tăng số replica không rút ngắn được thời gian chờ của từng request gọi LLM.

---

## 6. Kết luận

- 3 điều học được về benchmark & observability:
  1. Latency trung bình (`avg`) che giấu tail latency; cần đặt SLO theo `p95`/`p99` và đánh giá chất lượng theo `cost / câu đúng`.
  2. Ba trụ cột Metrics – Traces – Logs liên kết chặt chẽ với nhau qua `trace_id`: Grafana cho biết hệ thống đang chậm/lỗi, Jaeger chỉ ra đúng span gây chậm (`chat mock-llm-small`), còn log JSON cung cấp chi tiết lỗi.
  3. Metric hạ tầng không bắt được lỗi suy giảm chất lượng câu trả lời; cần kết hợp eval trên golden dataset làm quality gate trong CI/CD.
- Nếu đưa agent này lên production thật, nên bổ sung thêm metric/alert cho: tỉ lệ lỗi/timeout từ Redis (`redis_errors_total`), tỉ lệ hit/miss của rate limit (`429`) và cost guard (`402`), cùng chỉ số retrieval hit ratio / user feedback score.

...
