# Day 14 Lab — Mission Answers

> **Họ tên:** Nguyễn Đức Minh  
> **MSSV:** 2A202603765  
> **Lớp:** K5-L3B

---

## Part 1: Localhost vs Production

### Exercise 1.1: Anti-patterns trong `01-localhost-vs-production/develop/app.py`

1. **Hardcode secret trong mã nguồn (dòng 17–18):** `OPENAI_API_KEY = "sk-hardcoded-fake-key-never-do-this"` và `DATABASE_URL = "postgresql://admin:password123@localhost:5432/mydb"`. Nếu push lên GitHub (nhất là repo public), secret bị lộ ngay lập tức.
2. **Ghi log chứa secret bằng `print()` (dòng 33–34):** `print(f"[DEBUG] Using key: {OPENAI_API_KEY}")` làm lộ API key vào log; đồng thời dùng `print()` thay vì structured JSON logging nên khó lọc/truy vết trên hệ thống tập trung.
3. **Không có cấu hình qua biến môi trường (dòng 21–22, 52):** `DEBUG = True`, `MAX_TOKENS = 500`, `port=8000` được gán cứng trong code thay vì đọc từ env vars theo chuẩn 12-Factor.
4. **Không có endpoint health check (`/health`, `/ready`):** Platform (Docker, Railway, Render, Kubernetes) không biết được khi nào container sống hay chết để tự động restart hoặc ngắt traffic.
5. **Bind `host="localhost"` và bật `reload=True` (dòng 51, 53):** `localhost` chỉ nhận kết nối nội bộ, không nhận traffic từ bên ngoài container; `reload=True` tốn tài nguyên và gây mất ổn định trong production.

### Exercise 1.2: Kết quả gọi bản `develop`

```http
HTTP/1.1 200 OK
content-type: application/json

{"answer":"Đây là câu trả lời từ AI agent (mock). Trong production, đây sẽ là response từ OpenAI/Anthropic."}
```

### Exercise 1.3: Bảng so sánh `develop` vs `production`

| Tiêu chí | `develop/app.py` | `production/app.py` | Vì sao quan trọng trong Production? |
| :--- | :--- | :--- | :--- |
| **Config & Secrets** | Hardcode `OPENAI_API_KEY`, `DATABASE_URL`, `DEBUG = True` | Đọc qua `settings` từ biến môi trường (`os.getenv` / `.env`) | Tách biệt config khỏi code (12-Factor), không lộ secret lên Git, dùng 1 artifact cho nhiều môi trường. |
| **Logging** | `print("[DEBUG] ...")`, in cả API key | `logging` định dạng JSON có timestamp, level, không log secret | Log aggregator (Loki, Datadog, Cloud Logging) parse được JSON để tìm kiếm, lọc lỗi và tạo cảnh báo. |
| **Health & Readiness** | Không có | Có `GET /health` (liveness) và `GET /ready` (readiness) | Cho phép load balancer/platform biết khi nào instance sống và sẵn sàng nhận traffic. |
| **Lifecycle / Shutdown** | Không xử lý | Dùng `lifespan` chuyển `is_ready = False`, chờ request in-flight | Tránh cắt ngang request đang xử lý của người dùng khi deploy bản mới hoặc restart container. |
| **Network & Server** | `host="localhost"`, `port=8000`, `reload=True` | `0.0.0.0`, đọc `PORT` từ env, tắt `reload`, cấu hình CORS | Bắt buộc để chạy trong container và nhận `PORT` động do Railway/Render/Cloud Run cấp. |

---

## Part 2: Docker

### Exercise 2.1: Câu hỏi về `02-docker/develop/Dockerfile`

1. **Base image:** `python:3.11` (full Debian image, dung lượng lớn ~1 GB vì chứa nhiều build tools không cần lúc chạy).
2. **Working directory:** `WORKDIR /app` — mọi lệnh `COPY`, `RUN`, `CMD` sau đó thực thi trong `/app`.
3. **Thứ tự `COPY requirements.txt` trước `COPY . .`:** Tận dụng Docker layer cache. Khi chỉ sửa code mà không đổi `requirements.txt`, Docker dùng lại layer `pip install` đã cache thay vì cài lại toàn bộ thư viện.
4. **Hạn chế của bản develop:** Single-stage dùng image `python:3.11` quá nặng (~1.67 GB), chạy bằng quyền `root` (rủi ro bảo mật), thiếu `HEALTHCHECK` và thiếu `.dockerignore`.

### Exercise 2.2 & 2.3: Kích thước image đo được (`docker images`)

| Image | Tag | Dung lượng đo được |
| :--- | :--- | ---: |
| `my-agent` | `develop` | **1.67 GB** (1,670 MB) |
| `my-agent` | `advanced` | **240 MB** |
| **Chênh lệch** | | **Giảm 85.6%** (~1,430 MB) |

- Multi-stage (`python:3.11-slim` ở stage runtime) loại bỏ toàn bộ `gcc`, `libpq-dev`, header files và cache build ở stage `builder`, chỉ giữ lại Python runtime và các package đã cài đặt, chạy dưới user `appuser` (non-root).

### Exercise 2.4: Stack Docker Compose (`02-docker/production/`)

- **Kiến trúc các service:**
  `Client → Nginx (:80) → Agent (:8000, internal) → Redis (:6379, internal) & Qdrant (:6333, internal)`
- **Kiểm tra healthcheck container `my-agent:advanced`:**
  ```http
  HTTP/1.1 200 OK
  content-type: application/json

  {"status":"ok","uptime_seconds":1.8,"version":"2.0.0","timestamp":"2026-11-26T10:39:32.327505"}
  ```

---

## Part 3: Cloud Deployment

### Exercise 3.1 / 3.2: Deploy Agent Part 6 lên Cloud
- **Nền tảng:** Railway
- **URL Public:** https://k5-l3b-day14-nguyenducminh-2a202603765-deploymen-production.up.railway.app
- **Screenshots:** `screenshots/dashboard.png`, `screenshots/running.png`, `screenshots/test.png`

### So sánh `railway.toml` vs `render.yaml`
- **`railway.toml`:** Cấu hình ngắn gọn theo định dạng TOML (`[build]` chọn `builder = "DOCKERFILE"`, `[deploy]` đặt `healthcheckPath = "/health"`). Biến môi trường và secret (`AGENT_API_KEY`, `REDIS_URL`) được cấu hình trực tiếp trên Railway Dashboard hoặc CLI (`railway variables set`), không khai báo trong file.
- **`render.yaml`:** Cấu hình theo chuẩn Infrastructure-as-Code (Blueprint) bằng YAML, khai báo rõ `type: web`, `runtime: docker`, `healthCheckPath: /health` và danh sách `envVars` ngay trong file (với secret bắt buộc dùng `sync: false` hoặc `generateValue: true` để nhập qua Dashboard, không ghi thẳng giá trị).

### Exercise 3.3: Pipeline CI/CD Cloud Run (`03-cloud-deployment/production-cloud-run/`)
Dựa trên `cloudbuild.yaml` và `service.yaml`, pipeline CI/CD tự động chạy qua 4 bước tuần tự khi push code:
1. **`test`:** Dùng container `python:3.11-slim` cài `requirements.txt` và chạy `pytest tests/ -v` (chặn build nếu test fail).
2. **`build`:** Build Docker image gắn tag `$COMMIT_SHA` và `latest` (tận dụng `--cache-from` để tăng tốc).
3. **`push`:** Đẩy image lên Google Container Registry (`gcr.io/$PROJECT_ID/ai-agent`).
4. **`deploy`:** Gọi `gcloud run deploy` triển khai lên Cloud Run (`asia-southeast1`), cấu hình `min-instances=1` (tránh cold start), `max-instances=10`, giới hạn CPU/RAM (`1 vCPU`, `512Mi`), inject secret từ Google Secret Manager (`--set-secrets`) và gắn `livenessProbe` (`/health`) + `startupProbe` (`/ready`) như định nghĩa trong `service.yaml`.

---

## Part 4: API Security

### Exercise 4.1–4.3: Kết quả kiểm thử (`curl -i`)

1. **Bản `develop` — Thiếu API Key (`401 Unauthorized`):**
   ```http
   HTTP/1.1 401 Unauthorized
   content-type: application/json

   {"detail":"Missing API key. Include header: X-API-Key: <your-key>"}
   ```
2. **Bản `develop` — Có `X-API-Key` hợp lệ (`200 OK`):**
   ```http
   HTTP/1.1 200 OK
   content-type: application/json

   {"question":"Hello","answer":"Agent đang hoạt động tốt! (mock response) Hỏi thêm câu hỏi đi nhé."}
   ```
3. **Bản `production` — JWT hợp lệ (`student`/`demo123`, giới hạn 10 req/phút, token đã che):**
   ```http
   HTTP/1.1 200 OK
   content-type: application/json
   x-content-type-options: nosniff
   x-frame-options: DENY
   x-xss-protection: 1; mode=block
   referrer-policy: strict-origin-when-cross-origin

   {"question":"Hello","answer":"Agent đang hoạt động tốt! (mock response) Hỏi thêm câu hỏi đi nhé.","usage":{"requests_remaining":9,"budget_remaining_usd":1.6e-05}}
   ```
4. **Bản `production` — Vòng lặp vượt giới hạn (`429 Too Many Requests`):**
   - Các request 1–9 trả về `HTTP/1.1 200 OK`, từ request thứ 10 (tính thêm 1 request trước đó là đủ 10 req/phút) trả về:
   ```text
   HTTP/1.1 200 OK (x9)
   HTTP/1.1 429 Too Many Requests
   HTTP/1.1 429 Too Many Requests
   HTTP/1.1 429 Too Many Requests
   ```

### Exercise 4.4: Giải thích cơ chế Cost Guard & phân biệt với Rate Limit
- **Rate Limit** bảo vệ **tốc độ** (số request trên mỗi đơn vị thời gian, ví dụ 10 req/phút) để chống spam/DDoS, vượt ngưỡng trả **HTTP 429**.
- **Cost Guard** bảo vệ **ngân sách tiền** (tổng USD tiêu thụ dựa trên `input_tokens * price_in + output_tokens * price_out` lưu cộng dồn trong Redis theo ngày/tháng). Trước khi gọi LLM kiểm tra `check_budget()`, nếu vượt ngưỡng `DAILY_BUDGET_USD` / `MONTHLY_BUDGET_USD` thì chặn ngay với **HTTP 402**. Cần cả hai vì một request prompt quá dài hoặc gọi model đắt vẫn có thể đốt hết tiền dù không vượt ngưỡng rate limit.

---

## Part 5: Scaling & Reliability

### Exercise 5.1–5.5: Kết quả chạy `docker compose -p k5-day14-scaling up -d --build --scale agent=3` và `test_stateless.py`

```text
Session ID: babd7c7f-c0c8-4489-bea9-695380b2e85e
Request 1: [instance-c9b600] -> Q: What is Docker?
Request 2: [instance-ced666] -> Q: Why do we need containers?
Request 3: [instance-69115e] -> Q: What is Kubernetes?
Request 4: [instance-c9b600] -> Q: How does load balancing work?
Request 5: [instance-ced666] -> Q: What is Redis used for?

Total requests: 5
Instances used: {'instance-c9b600', 'instance-ced666', 'instance-69115e'}
✅ All requests served despite different instances!
Total messages: 10
✅ Session history preserved across all instances via Redis!
```

- **Liveness (`/health`) vs Readiness (`/ready`):** `/health` chỉ kiểm tra process còn sống (trả 200 kể cả khi Redis mất kết nối để tránh restart vòng lặp vô ích). `/ready` kiểm tra các dependency (như `redis_healthy()`), nếu mất Redis thì trả **503** để load balancer tạm ngừng điều hướng traffic tới instance đó.
- **Vì sao cần Stateless + Redis:** Khi chạy nhiều instance sau Nginx round-robin, mỗi request trong cùng 1 session có thể rơi vào các container khác nhau (`instance-c9b600`, `instance-ced666`, `instance-69115e`). Nếu lưu state/session/rate-limit trong RAM của từng process thì dữ liệu bị phân mảnh và mất sạch khi container restart. Lưu vào Redis giúp mọi instance dùng chung một nguồn trạng thái nhất quán.

---

## Part 6: Checklist Deliverable (`python check_production_ready.py`)

Chạy đầy đủ trong WSL2 Ubuntu (có Docker, `prod-check` image size **238 MB**):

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
  Result: 12/12 tiêu chí đạt · 43/43 checks passed
  🎉 PASS 12/12 — PRODUCTION READY! Deploy nào!
================================================================
```

---

## AI Log

- **Công cụ sử dụng:** Antigravity AI Assistant.
- **Mục đích:** Hỗ trợ cài đặt cấu trúc FastAPI production trong `06-lab-complete/` (auth, Redis rate limiter, cost guard, JSON logger, multi-stage Dockerfile, docker-compose, `railway.toml`, `render.yaml`), hướng dẫn thiết lập môi trường WSL2 + Python 3.11 (`uv`), và tổng hợp kết quả thực nghiệm chạy thật trên máy vào báo cáo.
- **Kiểm chứng:** Toàn bộ code Part 6 đã được chạy kiểm thử trực tiếp bằng `check_production_ready.py` đạt `PASS 12/12 (43/43 checks)`, các lệnh Part 1–5 đều được chạy thực tế trên WSL2/Docker để lấy output và số đo chính xác.
