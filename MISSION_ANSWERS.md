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

## AI log

- **CP1 (Part 1):**
  - *Hỏi gì:* Hỏi AI giải thích thêm về cơ chế `lifespan` kết hợp `SIGTERM` trong FastAPI/Uvicorn và rà soát lại danh sách anti-patterns mình đã liệt kê khi đối chiếu `develop/app.py` với `production/app.py`.
  - *Nhận gì:* Được gợi ý bổ sung thêm mục cấu hình `CORSMiddleware` và đối chiếu các dòng code cụ thể giữa hai phiên bản.
  - *Tự sửa & kiểm tra:* Tự đọc lại từng dòng trong `01-localhost-vs-production/develop/app.py` và `production/{app.py,config.py}` để xác nhận vị trí dòng code, tự dựng môi trường WSL2 (Python 3.12.3 `posix`), chạy cả hai bản `develop` và `production`, dùng `curl` kiểm thử `/ask`, `/health`, `/ready` và ghi lại kết quả thực tế.
- **CP2 (Part 2):**
  - *Hỏi gì:* Hỏi AI kiểm tra lại giải thích về cơ chế Docker layer cache (`COPY requirements.txt` trước `COPY . .`), sự khác nhau giữa `CMD` và `ENTRYPOINT`, và cách tính % chênh lệch kích thước image giữa single-stage và multi-stage.
  - *Nhận gì:* Được nhắc lưu ý kiểm tra trạng thái `healthy` của `agent` trước khi gọi qua Nginx để tránh lỗi `502 Bad Gateway` lúc container vừa khởi động.
  - *Tự sửa & kiểm tra:* Tự build `my-agent:develop` (`1.67GB`) và `my-agent:advanced` (`240MB`) trong WSL2, chạy container develop để test `/ask`, bật stack Docker Compose (`nginx`, `agent`, `redis`, `qdrant`), test `/health` và `/ask` qua Nginx rồi dọn stack bằng `docker compose down -v`.
