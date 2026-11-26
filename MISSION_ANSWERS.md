# Day 14 Lab - Mission Answers

## Part 1: Localhost vs Production

### Exercise 1.1: Anti-patterns found (`01-localhost-vs-production/develop/app.py`)

1. **Hardcode secrets trong source code** (`develop/app.py` dòng 17–18):
   - `OPENAI_API_KEY = "sk-hardcoded-fake-key-never-do-this"` và `DATABASE_URL = "postgresql://admin:password123@localhost:5432/mydb"`.
   - Nếu push lên GitHub public, key và mật khẩu DB bị lộ ngay lập tức (kể cả khi xóa ở commit sau vẫn còn trong git history).
   - *Đã sửa trong bản production:* `01-localhost-vs-production/production/config.py` dòng 27–32 đọc `OPENAI_API_KEY`, `AGENT_API_KEY` từ biến môi trường (`os.getenv(...)`), không lưu secret trong code.

2. **Không quản lý cấu hình tập trung / hardcode config** (`develop/app.py` dòng 21–22):
   - `DEBUG = True`, `MAX_TOKENS = 500` được gán cứng trong code, muốn đổi theo môi trường (dev/staging/prod) phải sửa code.
   - *Đã sửa trong bản production:* `production/config.py` dòng 14–50 gom toàn bộ cấu hình vào `Settings` đọc từ env vars và gọi `.validate()` để fail-fast khi `ENVIRONMENT=production` mà thiếu `AGENT_API_KEY`.

3. **Dùng `print()` thay cho structured logging và in lộ secret ra stdout** (`develop/app.py` dòng 33–38):
   - `print(f"[DEBUG] Using key: {OPENAI_API_KEY}")` vừa khó parse/lọc trong hệ thống thu thập log, vừa làm rò rỉ API key vào log.
   - *Đã sửa trong bản production:* `production/app.py` dòng 28–32 cấu hình `logging` xuất JSON (`{"time":..., "level":..., "msg":...}`) và dòng 111–122 chỉ log metadata (`question_length`, `client_ip`, `response_length`), không log secret.

4. **Thiếu health check và readiness endpoint** (`develop/app.py` dòng 42–43):
   - Không có `GET /health` hay `GET /ready`, nên cloud platform hoặc load balancer không biết app còn sống hay đã sẵn sàng nhận traffic.
   - *Đã sửa trong bản production:* `production/app.py` dòng 135–161 bổ sung `GET /health` (liveness probe) và `GET /ready` (readiness probe trả `503` khi `is_ready == False`).

5. **Bind `localhost`, hardcode `port=8000` và bật `reload=True`** (`develop/app.py` dòng 49–54):
   - `host="localhost"` khiến container/server không nhận kết nối từ bên ngoài; `port=8000` cố định không nhận `PORT` do cloud platform (Railway/Render) cấp; `reload=True` gây tốn tài nguyên và không ổn định trên production.
   - *Đã sửa trong bản production:* `production/config.py` dòng 17–19 mặc định `HOST=0.0.0.0`, đọc `PORT` từ env, `DEBUG=false` mặc định; `production/app.py` dòng 194–199 chỉ bật `reload` khi `settings.debug` là `True`.

6. **Không xử lý graceful shutdown** (`develop/app.py`):
   - Khi nhận `SIGTERM` từ platform/orchestrator, tiến trình tắt đột ngột, dễ cắt ngang request đang xử lý.
   - *Đã sửa trong bản production:* `production/app.py` dòng 40–68 dùng `lifespan` (`is_ready = False` khi shutdown) và dòng 180–189 đăng ký handler cho `signal.SIGTERM`.

---

### Exercise 1.2: Chạy bản basic (`01-localhost-vs-production/develop`)

Lệnh chạy trong WSL2:
```bash
cd 01-localhost-vs-production/develop
pip install -r requirements.txt
python app.py
```

Lệnh test:
```bash
curl -i -X POST "http://localhost:8000/ask?question=Hello"
```

Kết quả thực tế:
```text
HTTP/1.1 200 OK
date: Thu, 26 Nov 2026 08:23:53 GMT
server: uvicorn
content-length: 95
content-type: application/json

{"answer":"Agent đang hoạt động tốt! (mock response) Hỏi thêm câu hỏi đi nhé."}
```

---

### Exercise 1.3: So sánh `develop` vs `production`

| Feature | Develop (`develop/`) | Production (`production/`) | Tại sao quan trọng? |
|---|---|---|---|
| **Config** | Hardcode trong `app.py` (`DEBUG`, `MAX_TOKENS`, `port=8000`) | Đọc từ biến môi trường qua `config.py` (`Settings`), có `validate()` | Thay đổi cấu hình giữa dev/staging/prod mà không cần sửa code hay build lại image; fail-fast nếu thiếu cấu hình bắt buộc. |
| **Secrets** | Hardcode `OPENAI_API_KEY`, `DATABASE_URL` trong code | Đọc từ env vars (`os.getenv`), chỉ commit `.env.example` | Tránh lộ key/mật khẩu khi push lên Git; dễ xoay vòng (rotate) secret độc lập với mã nguồn. |
| **Network & Port** | `host="localhost"`, `port=8000`, `reload=True` | `host="0.0.0.0"`, `port` từ `PORT` env, `reload` tắt mặc định | `0.0.0.0` cho phép nhận traffic từ ngoài container; `PORT` động tương thích với Railway/Render; tắt `reload` để ổn định và an toàn. |
| **Health check** | Không có `/health` hay `/ready` | Có `GET /health` (liveness) và `GET /ready` (readiness, trả 503 khi chưa sẵn sàng) | Platform biết khi nào container treo để restart (`/health`) và load balancer biết khi nào instance sẵn sàng nhận request (`/ready`). |
| **Logging** | `print()` tự do, in cả `OPENAI_API_KEY` | `logging` xuất JSON có cấu trúc, không log secret | Log JSON dễ parse, lọc, tìm kiếm trên các hệ thống tập trung (Loki, Datadog, CloudWatch) và đảm bảo an toàn thông tin. |
| **Shutdown** | Tắt đột ngột | `lifespan` hạ `is_ready = False` + bắt `SIGTERM` | Không cắt ngang các request đang xử lý (in-flight) khi deploy phiên bản mới hoặc scale down. |
| **CORS** | Không cấu hình | `CORSMiddleware` đọc `ALLOWED_ORIGINS` từ env | Kiểm soát domain frontend nào được phép gọi API từ trình duyệt. |

Kết quả chạy kiểm thử bản `production` trong WSL2 (`cp .env.example .env && python app.py`):
- `GET /health`: `{"status":"ok","uptime_seconds":0.6,"version":"1.0.0","environment":"development","timestamp":"2026-11-26T08:24:12.201746+00:00"}`
- `GET /ready`: `{"ready":true}`
- `POST /ask` (`{"question":"Hello"}`): `{"question":"Hello","answer":"Tôi là AI agent được deploy lên cloud. Câu hỏi của bạn đã được nhận.","model":"gpt-4o-mini"}`

---

## Part 2: Docker

### Exercise 2.1: Dockerfile questions (`02-docker/develop/Dockerfile`)

1. **Base image:** `python:3.11` (bản đầy đủ của Python 3.11 trên Docker Hub, kèm sẵn nhiều công cụ hệ thống).
2. **Working directory:** `/app` (`WORKDIR /app`).
3. **Tại sao `COPY requirements.txt` trước `COPY . .` / `COPY app.py`:** Để tận dụng Docker layer cache. Khi chỉ sửa mã nguồn ứng dụng, các layer trước đó (`COPY requirements.txt` và `RUN pip install`) không thay đổi nên được tái sử dụng từ cache, tránh cài lại toàn bộ dependencies mỗi lần build.
4. **Khác biệt giữa `CMD` và `ENTRYPOINT`:** `ENTRYPOINT` cố định lệnh thực thi chính của container (khó bị ghi đè, trừ khi truyền `--entrypoint`), còn `CMD` cung cấp lệnh mặc định hoặc tham số mặc định cho `ENTRYPOINT` và sẽ bị ghi đè nếu truyền thêm command khi `docker run`.

### Exercise 2.2: Build và run (`my-agent:develop`)

Lệnh build và chạy:
```bash
docker build -f 02-docker/develop/Dockerfile -t my-agent:develop .
docker run -d -p 8000:8000 --name cp2-dev my-agent:develop
curl -i -s -X POST "http://localhost:8000/ask?question=What%20is%20Docker%3F"
```

Kết quả thực tế:
```text
HTTP/1.1 200 OK
date: Thu, 26 Nov 2026 08:45:41 GMT
server: uvicorn
content-length: 103
content-type: application/json

{"answer":"Container là cách đóng gói app để chạy ở mọi nơi. Build once, run anywhere!"}
```

### Exercise 2.3: Multi-stage build (`02-docker/production/Dockerfile`)

- **Stage 1 (`builder`):** Dùng `python:3.11-slim`, cài công cụ biên dịch (`gcc`, `libpq-dev`) và cài các thư viện Python bằng `pip install --no-cache-dir --user -r requirements.txt` vào `/root/.local`.
- **Stage 2 (`runtime`):** Dùng `python:3.11-slim`, tạo non-root user `appuser`, copy thư viện đã build từ Stage 1 (`/root/.local` -> `/home/appuser/.local`) cùng `main.py` và `utils/mock_llm.py`, cấu hình `HEALTHCHECK` và chạy `uvicorn` với quyền `appuser`.
- **Tại sao image nhỏ hơn:** Không mang theo `gcc`, `libpq-dev`, cache của `apt` sang image cuối cùng, đồng thời dùng `python:3.11-slim` thay cho `python:3.11` bản đầy đủ.

So sánh kích thước đo thực tế bằng `docker images | grep my-agent`:
- `my-agent:develop`: `1.67GB` (1,670 MB)
- `my-agent:advanced`: `240MB`
- Chênh lệch: giảm `1,430 MB` (nhỏ hơn `85.6%`)

### Exercise 2.4: Docker Compose stack (`02-docker/production/docker-compose.yml`)

Sơ đồ kiến trúc stack:
```text
Client
  │  (HTTP :80 / HTTPS :443)
  ▼
[nginx] (nginx:alpine, rate limit 10r/s, security headers)
  │  (bridge network: internal -> upstream agent:8000)
  ▼
[agent] (FastAPI + uvicorn, non-root appuser, không expose port ra host)
  ├──► [redis]  (redis:7-alpine, :6379, volume redis_data)
  └──► [qdrant] (qdrant/qdrant:v1.9.0, :6333, volume qdrant_data)
```

- **Services được khởi chạy:** `redis`, `qdrant`, `agent` (chờ `redis` và `qdrant` ở trạng thái `healthy` nhờ `depends_on` + `condition: service_healthy`), và `nginx`.
- **Cách giao tiếp:** Tất cả cùng nằm trong Docker bridge network `internal` và gọi nhau qua tên service (`agent:8000`, `redis://redis:6379/0`, `http://qdrant:6333`). Chỉ `nginx` mở port `80`/`443` ra máy host.

Kết quả kiểm thử qua Nginx:
```bash
curl -i -s http://localhost/health
```
```text
HTTP/1.1 200 OK
Server: nginx
Date: Thu, 26 Nov 2026 08:47:17 GMT
Content-Type: application/json
Content-Length: 96
Connection: keep-alive
X-Frame-Options: DENY
X-Content-Type-Options: nosniff
X-XSS-Protection: 1; mode=block

{"status":"ok","uptime_seconds":11.8,"version":"2.0.0","timestamp":"2026-11-26T08:47:17.177956"}
```

```bash
curl -i -s -X POST http://localhost/ask -H "Content-Type: application/json" -d '{"question": "Explain microservices"}'
```
```text
HTTP/1.1 200 OK
Server: nginx
Date: Thu, 26 Nov 2026 08:47:17 GMT
Content-Type: application/json
Content-Length: 103
Connection: keep-alive
X-Frame-Options: DENY
X-Content-Type-Options: nosniff
X-XSS-Protection: 1; mode=block

{"answer":"Tôi là AI agent được deploy lên cloud. Câu hỏi của bạn đã được nhận."}
```

---

## Part 3: Cloud Deployment

### Exercise 3.1 / 3.2: Deploy Agent lên Cloud (Render)

- **Platform:** Render (deploy trực tiếp từ `06-lab-complete/` bằng Docker + Render Redis).
- **Public URL:** https://k5-l3b-day14-trantrungkien-2a202604014.onrender.com
- **Screenshots:**
  - [Dashboard](screenshots/dashboard.png)
  - [Service running](screenshots/running.png)
  - [Test results](screenshots/test.png)

**So sánh `railway.toml` và `render.yaml`:**

| Tiêu chí | `railway.toml` | `render.yaml` |
|---|---|---|
| **Định dạng** | TOML | YAML (Blueprint IaC) |
| **Cách khai báo build** | `[build] builder = "DOCKERFILE"` | `runtime: docker` (hoặc `python` với `buildCommand` / `startCommand`) |
| **Health check** | `[deploy] healthcheckPath = "/health"` | `healthCheckPath: /health` |
| **Quản lý Redis & Env** | Thêm Redis service trên UI/CLI và nối `REDIS_URL` qua Variables | Có thể khai báo luôn `type: redis` và `envVars` (`sync: false` / `generateValue: true`) trong cùng file YAML |

### Exercise 3.3: Google Cloud Run Pipeline (`03-cloud-deployment/production-cloud-run/`)

- `cloudbuild.yaml` định nghĩa pipeline CI/CD 4 bước tự động khi push lên `main`: (1) chạy `pytest` trên `python:3.11-slim`, (2) build Docker image gắn tag `$COMMIT_SHA` và `latest` có cache, (3) push image lên Container Registry (`gcr.io/$PROJECT_ID/ai-agent`), và (4) gọi `gcloud run deploy` với `min-instances=1`, `max-instances=10`, inject secret từ Secret Manager.
- `service.yaml` mô tả cấu hình Knative/Cloud Run chi tiết: giới hạn tài nguyên (`cpu: 1`, `memory: 512Mi`), `containerConcurrency: 80`, lấy `OPENAI_API_KEY` và `AGENT_API_KEY` qua `secretKeyRef`, và cấu hình `livenessProbe` (`/health`) cùng `startupProbe` (`/ready`).

---

## Part 4: API Security

### Exercise 4.1: API Key Authentication (`04-api-gateway/develop/app.py`)

Chạy server với `AGENT_API_KEY=secret-key-123 python app.py`:

1. **Không có `X-API-Key` (`401 Unauthorized`):**
```bash
curl -i -s -X POST http://localhost:8000/ask -H "Content-Type: application/json" -d '{"question": "Hello"}'
```
```text
HTTP/1.1 401 Unauthorized
date: Thu, 26 Nov 2026 09:02:06 GMT
server: uvicorn
content-length: 67
content-type: application/json

{"detail":"Missing API key. Include header: X-API-Key: <your-key>"}
```

2. **Có `X-API-Key` hợp lệ (`200 OK`):**
```bash
curl -i -s -X POST http://localhost:8000/ask -H "X-API-Key: secret-key-123" -H "Content-Type: application/json" -d '{"question": "Hello"}'
```
```text
HTTP/1.1 200 OK
date: Thu, 26 Nov 2026 09:02:06 GMT
server: uvicorn
content-length: 122
content-type: application/json

{"question":"Hello","answer":"Tôi là AI agent được deploy lên cloud. Câu hỏi của bạn đã được nhận."}
```

### Exercise 4.2: JWT Authentication (`04-api-gateway/production/`)

1. **Flow trong `auth.py`:** `POST /auth/token` xác thực `username`/`password` (tài khoản `student` / `demo123` có `role="user"`), ký JWT bằng thuật toán `HS256` với payload gồm `sub`, `role`, `iat`, `exp` (hết hạn sau 60 phút). Khi gọi `POST /ask`, `verify_token` giải mã và kiểm tra chữ ký + thời hạn token từ header `Authorization: Bearer <token>`.

2. **Gọi `/ask` không có token (`401 Unauthorized`):**
```bash
curl -i -s -X POST http://localhost:8000/ask -H "Content-Type: application/json" -d '{"question": "Explain JWT"}'
```
```text
HTTP/1.1 401 Unauthorized
date: Thu, 26 Nov 2026 09:02:08 GMT
server: uvicorn
www-authenticate: Bearer
content-length: 76
content-type: application/json
x-content-type-options: nosniff
x-frame-options: DENY
x-xss-protection: 1; mode=block
referrer-policy: strict-origin-when-cross-origin

{"detail":"Authentication required. Include: Authorization: Bearer <token>"}
```

3. **Lấy token tại `POST /auth/token` và gọi `/ask` (`200 OK`):**
```bash
TOKEN="<masked-jwt-token>"
curl -i -s -X POST http://localhost:8000/ask -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" -d '{"question": "Explain JWT"}'
```
```text
HTTP/1.1 200 OK
date: Thu, 26 Nov 2026 09:02:08 GMT
server: uvicorn
content-length: 215
content-type: application/json
x-content-type-options: nosniff
x-frame-options: DENY
x-xss-protection: 1; mode=block
referrer-policy: strict-origin-when-cross-origin

{"question":"Explain JWT","answer":"Đây là câu trả lời từ AI agent (mock). Trong production, đây sẽ là response từ OpenAI/Anthropic.","usage":{"requests_remaining":9,"budget_remaining_usd":2.1e-05}}
```

### Exercise 4.3: Rate Limiting (`04-api-gateway/production/rate_limiter.py`)

- **Thuật toán:** Sliding Window Counter — lưu danh sách timestamp các request của từng `user_id` trong `deque`, mỗi lần kiểm tra sẽ loại bỏ các timestamp cũ hơn `now - window_seconds`.
- **Giới hạn:** `rate_limiter_user` cho phép `10` requests / `60` giây; `rate_limiter_admin` cho phép `100` requests / `60` giây.
- **Phân quyền / bypass cho admin:** Trong `app.py`, kiểm tra `role == "admin"` để chuyển sang `rate_limiter_admin` (hoặc bỏ qua bước `limiter.check()` nếu muốn bypass hoàn toàn).

Kết quả chạy vòng lặp gọi `/ask` với token của `student`:
```text
req 2 -> HTTP 200
req 3 -> HTTP 200
req 4 -> HTTP 200
req 5 -> HTTP 200
req 6 -> HTTP 200
req 7 -> HTTP 200
req 8 -> HTTP 200
req 9 -> HTTP 200
req 10 -> HTTP 200
req 11 -> HTTP 429
```

Response đầy đủ khi vượt giới hạn (`429 Too Many Requests`):
```text
HTTP/1.1 429 Too Many Requests
date: Thu, 26 Nov 2026 09:02:09 GMT
server: uvicorn
x-ratelimit-limit: 10
x-ratelimit-remaining: 0
x-ratelimit-reset: 1795683790
retry-after: 59
content-length: 98
content-type: application/json
x-content-type-options: nosniff
x-frame-options: DENY
x-xss-protection: 1; mode=block
referrer-policy: strict-origin-when-cross-origin

{"detail":{"error":"Rate limit exceeded","limit":10,"window_seconds":60,"retry_after_seconds":59}}
```

### Exercise 4.4: Cost Guard (`04-api-gateway/production/cost_guard.py`)

- **Cách hoạt động:** `CostGuard` theo dõi `input_tokens` và `output_tokens` theo từng `user_id` mỗi ngày (`UsageRecord`), tính chi phí theo đơn giá token (`PRICE_PER_1K_INPUT_TOKENS`, `PRICE_PER_1K_OUTPUT_TOKENS`). Trước khi gọi LLM, `check_budget()` kiểm tra tổng chi phí toàn hệ thống (`global_daily_budget_usd = $10.0`, vượt thì trả `503`) và ngân sách ngày của từng user (`daily_budget_usd = $1.0`, vượt thì trả `402 Payment Required`), đồng thời log cảnh báo khi đạt `80%`. Sau khi LLM trả lời, `record_usage()` cộng dồn token và chi phí.
- **Triển khai production:** Lưu mức chi tiêu vào Redis (ví dụ key `budget:{user_id}:{YYYY-MM}` hoặc theo ngày kèm TTL) bằng `incrbyfloat` thay vì dict trong RAM để không mất dữ liệu khi restart và dùng chung được giữa nhiều instance.
- **Tại sao cần cả Rate Limit và Cost Guard:** Rate limit kiểm soát **tốc độ** request (chống spam/DoS, bảo vệ CPU/băng thông), còn Cost Guard kiểm soát **tiền** (ngân sách LLM). Một user gọi chậm đúng rate limit nhưng gửi prompt/context rất dài vẫn có thể làm đội chi phí nếu thiếu Cost Guard; ngược lại có Cost Guard nhưng thiếu Rate limit thì server vẫn dễ bị quá tải bởi lượng request lớn.

---

## Part 5: Scaling & Reliability

### Exercise 5.1 & 5.2: Health checks & Graceful shutdown (`05-scaling-reliability/develop/app.py`)

- **Liveness (`/health`) vs Readiness (`/ready`):**
  - `GET /health` (Liveness probe) kiểm tra tiến trình ứng dụng còn sống hay không; nếu fail liên tục, platform/orchestrator sẽ restart container.
  - `GET /ready` (Readiness probe) kiểm tra instance đã sẵn sàng nhận traffic chưa (ví dụ đã khởi tạo xong, kết nối được Redis/DB, chưa ở trạng thái shutdown); nếu trả `503`, load balancer tạm ngừng route request mới vào instance đó mà không restart container.

- **Graceful shutdown:** Khi nhận `SIGTERM` (`signal 15`), `lifespan` chuyển `_is_ready = False` để `/ready` trả `503` (ngừng nhận request mới từ load balancer) và chờ `_in_flight_requests` về `0` (tối đa 30s) trước khi đóng process.

Kết quả chạy kiểm thử bản `develop` trong WSL2:
- `GET /health`: `{"status":"ok","uptime_seconds":0.7,"version":"1.0.0","environment":"development","timestamp":"2026-11-26T09:30:59.806412+00:00","checks":{"memory":{"status":"ok","note":"psutil not installed"}}}`
- `GET /ready`: `{"ready":true,"in_flight_requests":1}`
- Log khi gửi `kill -TERM`:
```text
INFO:     Waiting for application shutdown.
2026-11-26 16:31:00,006 INFO 🔄 Graceful shutdown initiated...
2026-11-26 16:31:00,006 INFO ✅ Shutdown complete
INFO:     Application shutdown complete.
INFO:     Finished server process [4795]
2026-11-26 16:31:00,006 INFO Received signal 15 — uvicorn will handle graceful shutdown
```

### Exercise 5.3–5.5: Stateless design & Load balancing (`05-scaling-reliability/production/`)

- **Vì sao state trong RAM hỏng khi chạy nhiều instance:** Mỗi container/instance có vùng nhớ RAM độc lập. Nếu lưu `conversation_history` trong RAM của từng instance, khi Nginx load balancer điều phối các request liên tiếp của cùng một session sang các instance khác nhau, instance mới sẽ không thấy lịch sử hội thoại trước đó, dẫn đến mất ngữ cảnh hoặc lỗi session. Khi tách state ra Redis dùng chung, mọi instance đều stateless và đọc/ghi cùng một nguồn dữ liệu.

- **Kết quả chạy `docker compose -p k5-day14-scaling up -d --build --scale agent=3` và `python test_stateless.py`:**
```text
============================================================
Stateless Scaling Demo
============================================================

Session ID: cd029c01-e652-43d6-97e3-39b88793d244

Request 1: [instance-415ad0]
  Q: What is Docker?
  A: Container là cách đóng gói app để chạy ở mọi nơi. Build once, run anywhere!...

Request 2: [instance-9fd78a]
  Q: Why do we need containers?
  A: Tôi là AI agent được deploy lên cloud. Câu hỏi của bạn đã được nhận....

Request 3: [instance-415ad0]
  Q: What is Kubernetes?
  A: Tôi là AI agent được deploy lên cloud. Câu hỏi của bạn đã được nhận....

Request 4: [instance-6ab913]
  Q: How does load balancing work?
  A: Agent đang hoạt động tốt! (mock response) Hỏi thêm câu hỏi đi nhé....

Request 5: [instance-9fd78a]
  Q: What is Redis used for?
  A: Đây là câu trả lời từ AI agent (mock). Trong production, đây sẽ là response từ O...

------------------------------------------------------------
Total requests: 5
Instances used: {'instance-6ab913', 'instance-415ad0', 'instance-9fd78a'}
✅ All requests served despite different instances!

--- Conversation History ---
Total messages: 10
  [user]: What is Docker?...
  [assistant]: Container là cách đóng gói app để chạy ở mọi nơi. Build once...
  [user]: Why do we need containers?...
  [assistant]: Tôi là AI agent được deploy lên cloud. Câu hỏi của bạn đã đư...
  [user]: What is Kubernetes?...
  [assistant]: Tôi là AI agent được deploy lên cloud. Câu hỏi của bạn đã đư...
  [user]: How does load balancing work?...
  [assistant]: Agent đang hoạt động tốt! (mock response) Hỏi thêm câu hỏi đ...
  [user]: What is Redis used for?...
  [assistant]: Đây là câu trả lời từ AI agent (mock). Trong production, đây...

✅ Session history preserved across all instances via Redis!
```

- **Giải thích kết quả:** 5 request trong cùng `session_id` được Nginx phân tán qua cả 3 instance (`instance-415ad0`, `instance-9fd78a`, `instance-6ab913`), nhưng khi gọi `GET /chat/{session_id}/history` vẫn thu được đủ `10` message (5 cặp hỏi–đáp) theo đúng thứ tự nhờ toàn bộ lịch sử được lưu tập trung trong Redis.

---

## Part 6: Final Project (`06-lab-complete/`)

Kết quả chạy `python check_production_ready.py` trong WSL2:

```text
================================================================
  📋 Checklist Deliverable
     ✅ Dockerfile (multi-stage, < 500 MB)
     ✅ docker-compose.yml (agent + redis)
     ✅ .dockerignore
     ✅ Health check endpoint (GET /health)
     ✅ Readiness endpoint (GET /ready)
     ✅ API Key authentication
     ✅ Rate limiting
     ✅ Cost guard
     ✅ Config từ environment variables
     ✅ Structured logging
     ✅ Graceful shutdown
     ✅ Public URL ready (Railway / Render config)
----------------------------------------------------------------
  Result: 12/12 tiêu chí đạt · 41/41 checks passed
  🎉 PASS 12/12 — PRODUCTION READY! Deploy nào!
================================================================
```

---

## AI log

- **CP1 (Part 1):**
  - *Hỏi gì:* Hỏi AI giải thích thêm về cơ chế `lifespan` kết hợp `SIGTERM` trong FastAPI/Uvicorn và rà soát lại danh sách anti-patterns mình đã liệt kê khi đối chiếu `develop/app.py` với `production/app.py`.
  - *Nhận gì:* Được gợi ý bổ sung thêm mục cấu hình `CORSMiddleware` và đối chiếu các dòng code cụ thể giữa hai phiên bản.
  - *Tự sửa & kiểm tra:* Tự đọc lại từng dòng trong `01-localhost-vs-production/develop/app.py` và `production/{app.py,config.py}` để xác nhận vị trí dòng code, tự dựng môi trường WSL2 (Python 3.12.3 `posix`), chạy cả hai bản `develop` và `production`, dùng `curl` kiểm thử `/ask`, `/health`, `/ready` và ghi lại kết quả thực tế.
- **CP2 (Part 2):**
  - *Hỏi gì:* Hỏi AI kiểm tra lại giải thích về cơ chế Docker layer cache (`COPY requirements.txt` trước `COPY . .`), sự khác nhau giữa `CMD` và `ENTRYPOINT`, và cách tính % chênh lệch kích thước image giữa single-stage và multi-stage.
  - *Nhận gì:* Được nhắc lưu ý kiểm tra trạng thái `healthy` của `agent` trước khi gọi qua Nginx để tránh lỗi `502 Bad Gateway` lúc container vừa khởi động.
  - *Tự sửa & kiểm tra:* Tự build `my-agent:develop` (`1.67GB`) và `my-agent:advanced` (`240MB`) trong WSL2, chạy container develop để test `/ask`, bật stack Docker Compose (`nginx`, `agent`, `redis`, `qdrant`), test `/health` và `/ask` qua Nginx rồi dọn stack bằng `docker compose down -v`.
- **CP3 (Part 4):**
  - *Hỏi gì:* Hỏi AI kiểm tra lại sự khác biệt về vai trò giữa Rate Limit (`429`) và Cost Guard (`402`) trong kiến trúc bảo vệ API LLM.
  - *Nhận gì:* Được nhắc chú ý sử dụng endpoint `/auth/token` với tài khoản `student` / `demo123` trong `04-api-gateway/production/auth.py` và che token trước khi lưu output vào bài.
  - *Tự sửa & kiểm tra:* Tự đọc `auth.py`, `rate_limiter.py`, `cost_guard.py`, cài `requirements.txt` vào `~/.venv-day14` trong WSL2, chạy cả bản `develop` và `production`, tự chạy vòng lặp `curl -i` kiểm chứng đủ các mã `401`, `200`, `429` và tổng hợp câu trả lời vào `MISSION_ANSWERS.md`.
- **CP4 (Part 5):**
  - *Hỏi gì:* Hỏi AI tóm tắt ngắn gọn ranh giới giữa liveness (`/health`) và readiness (`/ready`) khi chạy sau load balancer.
  - *Nhận gì:* Được làm rõ `/ready` trả `503` để load balancer ngừng đẩy traffic mới lúc shutdown/mất dependency mà không cần restart container như `/health`.
  - *Tự sửa & kiểm tra:* Tự chạy `05-scaling-reliability/develop/app.py` để test `/health`, `/ready` và gửi `SIGTERM` xem log graceful shutdown; sau đó chạy stack Docker Compose với `--scale agent=3` (`-p k5-day14-scaling`), chạy `test_stateless.py` kiểm chứng 5 request phân tán qua 3 instance vẫn giữ đủ 10 message trong Redis rồi dọn stack bằng `docker compose down -v`.
- **CP5 (Part 6):**
  - *Hỏi gì:* Hỏi AI rà soát hợp đồng chấm điểm của `06-lab-complete/README.md` (cụ thể là yêu cầu `uvicorn` làm PID 1 cho `docker stop`, cấu trúc JSON log, và cách dùng Redis sorted set cho rate limit).
  - *Nhận gì:* Được gợi ý dùng `exec uvicorn ...` trong `CMD` của `Dockerfile`, `uuid` kết hợp timestamp cho member của sorted set trong Redis, và `secrets.compare_digest` khi kiểm tra `X-API-Key`.
  - *Tự sửa & kiểm tra:* Tự hoàn thiện các file trong `06-lab-complete/app/` (`config.py`, `redis_client.py`, `auth.py`, `rate_limiter.py`, `cost_guard.py`, `main.py`) cùng `Dockerfile`, `.dockerignore`, `docker-compose.yml`, `.env.example`, `railway.toml`; chạy `python check_production_ready.py` chế độ đầy đủ trong WSL2 đạt `PASS 12/12` (`41/41 checks passed`, image `238 MB`).
- **CP6 (Part 3):**
  - *Hỏi gì:* Hỏi AI kiểm tra sự khác nhau giữa `railway.toml` và `render.yaml` khi deploy thư mục `06-lab-complete/` và tóm tắt pipeline trong `cloudbuild.yaml` / `service.yaml`.
  - *Nhận gì:* Được đối chiếu cấu trúc khai báo build, healthcheck, secret (`sync: false` / `generateValue: true`) và các bước CI/CD trên Cloud Run.
  - *Tự sửa & kiểm tra:* Tự tạo Redis và Web Service trên Render trỏ vào `06-lab-complete`, cấu hình `AGENT_API_KEY` và `REDIS_URL` trên dashboard, chạy `curl` kiểm thử `/health` (200), `/ready` (200), `/ask` thiếu key (401) và có key (200), lưu 3 ảnh vào `screenshots/*.png`, chạy lại `check_production_ready.py --public-url` để xác nhận URL public hoạt động và hoàn thiện `DEPLOYMENT.md`.
- **CP7 (Part 7 Bước 1):**
  - *Hỏi gì:* Hỏi AI kiểm tra đối chiếu các keyword còn thiếu từ `eval_v2.json` cho hai câu `security-02` và `scaling-03` và giải thích vì sao `p95`/`p99` và `cost / câu đúng` phản ánh đúng hơn `avg` và `cost / câu`.
  - *Nhận gì:* Được gợi ý bổ sung 2 entry vào `KNOWLEDGE_BASE` trong `mock_llm.py` (không sửa `golden_dataset.jsonl`) và đối chiếu cách `run_eval.py` trả exit code `0`/`1` để làm quality gate trong CI.
  - *Tự sửa & kiểm tra:* Tự chạy `load_test.py` ở 4 mức concurrency (`1, 10, 50, 100`) và 3 mức `MOCK_SLOW_RATE` (`0, 0.03, 0.1`), chạy `eval/run_eval.py` cho v1, v2 và v2 sau khi sửa `KNOWLEDGE_BASE` đạt `23/23 (100.0%)` với 0 regression (`Quality gate ✅ PASS`), copy JSON sang `reports/` và điền số liệu thật vào `BENCHMARK_REPORT.md`.
- **CP8 (Part 7 Bước 2):**
  - *Hỏi gì:* Hỏi AI hỗ trợ kiểm tra nguyên nhân container `agent` lỗi `ModuleNotFoundError: No module named 'uvicorn'` khi chạy stack observability và cách đọc thông số từ CSV Locust + trace Jaeger.
  - *Nhận gì:* Phát hiện `Dockerfile` trong `benchmark-observability/production/` đặt `useradd -d /app` nhưng copy `.local` vào `/home/agent/.local` mà thiếu `ENV PYTHONUSERBASE=/home/agent/.local`.
  - *Tự sửa & kiểm tra:* Tự thêm `ENV PYTHONUSERBASE=/home/agent/.local` vào `Dockerfile`, bật stack `-p k5-day14-observability`, chạy Locust headless 2 phút cho `scale=1` và `scale=3`, chạy thí nghiệm `MOCK_ERROR_RATE=0.2` + `MOCK_SLOW_RATE=0.3` ghi nhận `AgentHighErrorRate` (`86s`) và `AgentHighLatencyP95` (`148s`) cùng firing, chạy `promtool test rules`, chụp đủ 4 ảnh vào `screenshots/` và dọn stack sạch bằng `docker compose down -v`.
