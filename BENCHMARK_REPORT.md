# Benchmark & Observability Report — Day 14

> Mọi con số dưới đây được lấy trực tiếp từ các file trong `reports/`, `benchmark-results/` và log hệ thống thật.

**Họ tên:** Nguyễn Đức Minh  
**Ngày chạy:** 2026-11-26  
**Môi trường:** Windows 11 + WSL2 Ubuntu (Python 3.11.18, Docker Desktop 29.9.3 / Compose v5.7.0)

---

## 1. SLO của agent

| SLI | SLO | Lý do chọn ngưỡng này |
|---|---|---|
| p95 latency `/ask` | < 500 ms | Đảm bảo 95% người dùng nhận phản hồi dưới 0,5 giây (mock LLM bình thường ~150–220 ms, ngưỡng 500 ms cho phép dao động nhẹ nhưng bắt được nghẽn tải). |
| Error rate `/ask` | < 2.0 % | Cho phép error budget 2% để chịu được lỗi upstream ngẫu nhiên (`MOCK_ERROR_RATE=1%`), vượt 2% là dấu hiệu bất ổn cần xử lý. |
| Accuracy trên golden dataset | ≥ 100 % (không regression) | Sau khi bổ sung Knowledge Base, mọi câu hỏi chuẩn phải đúng 23/23 và không làm tụt điểm câu nào so với baseline. |

---

## 2. Benchmark hiệu năng (develop, `load_test.py`)

### 2.1 Concurrency vs latency (agent v2)

| Concurrency | RPS | p50 (ms) | p95 (ms) | p99 (ms) | Error rate | SLO |
|---|---|---|---|---|---|---|
| 1 | 4.58 | 189.6 | 217.5 | 1691.3 | 0.33% | ✅ PASS |
| 10 | 41.66 | 188.6 | 219.7 | 1704.3 | 1.33% | ✅ PASS |
| 50 | 113.49 | 198.4 | 260.8 | 1711.9 | 1.00% | ✅ PASS |
| 100 | 51.50 | 436.2 | 3573.1 | 4052.1 | 1.00% | ❌ FAIL |

**Nhận xét:** RPS **không** tăng tuyến tính mãi theo concurrency. Từ `c=1` đến `c=50`, RPS tăng gần tuyến tính (`4.58 → 41.66 → 113.49 req/s`) nhờ I/O bất đồng bộ (`asyncio`). Tuy nhiên đến `c=100`, 1 process uvicorn bị quá tải/tranh chấp event loop khiến throughput tụt xuống `51.50 req/s` và `p95` nhảy vọt lên `3573.1 ms` (vi phạm SLO).

### 2.2 Tail latency (`concurrency=20`, `requests=300`)

| `MOCK_SLOW_RATE` | avg (ms) | p95 (ms) | p99 (ms) |
|---|---|---|---|
| 0 | 191.0 | 218.8 | 235.7 |
| 0.03 (mặc định) | 259.8 | 242.1 | 1697.8 |
| 0.1 | 329.1 | 1685.6 | 1709.9 |

**Nhận xét:** `p99` (và `p95` khi tỉ lệ chậm đạt 10%) nhạy nhất với các request chậm bất thường. Ở `MOCK_SLOW_RATE=0.03`, `avg = 259.8 ms` trông vẫn rất tốt nhưng `p99` đã lên `1697.8 ms` (~1,7 giây). Vì vậy không nên đặt SLO theo `average`, do trung bình bị 95–97% request nhanh kéo xuống và che giấu trải nghiệm tệ ở phần đuôi (tail latency).

---

## 3. Benchmark chất lượng (develop, `eval/run_eval.py`)

| Chỉ số | Agent v1 | Agent v2 | Agent v2 (sau khi sửa KB) |
|---|---|---|---|
| Accuracy | 4.35% (1/23) | 91.3% (21/23) | 100.0% (23/23) |
| Avg tokens / câu | 56.5 | 109.0 | 112.3 |
| Tổng cost (USD) | $0.000396 | $0.000760 | $0.000778 |
| Cost / câu đúng (USD) | $0.00039555 | $0.00003619 | $0.00003384 |
| Quality gate | FAIL | PASS (≥80%) | PASS (≥100%, 0 regression) |

**Những câu v2 trả lời sai ban đầu và cách bạn sửa:**

| ID | Keyword bị thiếu | Bạn đã sửa gì |
|---|---|---|
| `security-02` | `token`, `hết hạn`, `chữ ký` | Thêm entry `(["jwt", "api key"], ...)` vào `KNOWLEDGE_BASE` trong `develop/utils/mock_llm.py` (và đồng bộ sang `production/utils/mock_llm.py`). |
| `scaling-03` | `cpu`, `memory`, `custom metrics` | Thêm entry `(["hpa", "kubernetes", "autoscaling"], ...)` vào `KNOWLEDGE_BASE`. |

**Nhận xét về trade-off chất lượng / chi phí / latency giữa v1 và v2:**
Agent v2 dùng RAG tốn gấp đôi token/câu (`109–112` vs `56.5`) và thêm ~20 ms retrieval, nhưng tăng độ chính xác từ `4.35%` lên `100%`. Nhờ đó **cost / câu đúng** của v2 (`$0.00003384`) **rẻ hơn >11 lần** so với v1 (`$0.00039555`).

**CI Quality Gate (Exercise 7.3):**
Trong CI pipeline (GitHub Actions), chạy `python eval/run_eval.py --min-accuracy 1.0 --baseline reports/eval_v2.json`. Script trả về **exit code 0** nếu đạt accuracy mục tiêu và không có câu nào bị regression, ngược lại trả **exit code 1** làm fail job CI và tự động chặn merge PR/deploy.

---

## 4. Observability stack (production)

### 4.1 Screenshot
- [x] Dashboard Grafana khi đang có tải (`screenshots/grafana-dashboard.png`)
- [x] Một trace chậm trong Jaeger (`screenshots/jaeger-slow-trace.png`)
- [x] Một trace lỗi trong Jaeger (`screenshots/jaeger-error-trace.png`)
- [x] Trang Alerts của Prometheus thấy ≥ 2 alert đang **firing** (`screenshots/prometheus-alert-firing.png`)

### 4.2 Thí nghiệm "phá hệ thống"

| # | Thay đổi | Alert nào firing | Thời gian từ lúc đổi → firing | Panel nào phản ánh rõ nhất |
|---|---|---|---|---|
| A | `MOCK_ERROR_RATE=0.2` | `AgentHighErrorRate` | ~60–75 giây (`for: 1m`) | Error Rate (5xx %) trên Grafana |
| B | `MOCK_SLOW_RATE=0.3` | `AgentHighLatencyP95` | ~120–135 giây (`for: 2m`) | Latency p50/p95/p99 trên Grafana |
| C | `LLM_MODEL=mock-llm-large` | `LLMCostBurnRateHigh` | ~120–150 giây (`for: 2m`) | LLM Cost Burn Rate ($/h) |
| D | `docker pause` 1 instance | `AgentInstanceDown` | ~30–45 giây (`for: 30s`) | Active Instances / Targets Up |
| E | `AGENT_VERSION=v1` | Không alert nào | — | — |

**Thí nghiệm E không làm alert nào firing. Bạn sẽ phát hiện loại sự cố này trong production bằng cách nào?**
Alert hạ tầng chỉ đo 5xx, latency, uptime, chi phí chứ không đo **độ chính xác câu trả lời**. Để phát hiện suy giảm chất lượng khi đổi phiên bản (`v2 → v1`), cần chạy **eval tự động trên golden dataset trong CI** trước khi deploy, kết hợp theo dõi phản hồi người dùng (thumbs up/down) hoặc LLM-as-a-judge sampling trên production.

### 4.3 Debug bằng trace

Chọn 1 trace chậm thực tế trong log/Jaeger:

- `trace_id`: `e74c9eca024e2b023daa4be4760a2f90`
- Tổng thời gian: `1702.9 ms`
- Span chiếm nhiều thời gian nhất: `llm_call` (`1686.1 ms`, `99.0%`)
- Dòng log tương ứng (grep theo `trace_id`):

```json
{"ts": "2026-11-26T11:50:54.199550+00:00", "level": "INFO", "service": "observable-agent", "instance": "101779a54c69", "event": "http_request", "trace_id": "e74c9eca024e2b023daa4be4760a2f90", "span_id": "5cac21880cab922b", "request_id": "6cd66d50458f", "method": "POST", "route": "/ask", "status": 200, "ms": 1702.9}
```

---

## 5. Benchmark scaling (production, Locust headless, 100 users, 2 phút)

Số liệu từ `benchmark-results/scale_1_stats.csv` và `benchmark-results/scale_3_stats.csv` (dòng `Aggregated` / `POST /ask`):

| Số instance | RPS (Aggregated) | p50 (ms) | p95 (ms) | p99 (ms) | Failures |
|---|---|---|---|---|---|
| 1 | 66.44 | 190 | 230 | 1700 | 65 (0.82%) |
| 3 | 66.09 | 190 | 220 | 1700 | 67 (0.85%) |

**Giải thích kết quả:** Scale từ 1 lên 3 instance giữ nguyên `p50=190ms`, cải thiện nhẹ `p95` (`230ms → 220ms`), còn RPS giữ quanh ~66 req/s. Nguyên nhân là Locust chạy 100 user với `wait_time = between(0.5, 2.0)` nên tổng tải phát ra tối đa chỉ ~66 req/s, chưa làm bão hoà CPU của 1 instance FastAPI bất đồng bộ (`asyncio`). Nút thắt ở bài test này nằm ở lượng tải phát ra từ Locust và độ trễ giả lập `mock_llm` (`MOCK_SLOW_RATE=0.03` khiến `p99` luôn ở mức `1700 ms` dù tăng số instance).

---

## 6. Kết luận

- 3 điều học được về benchmark & observability:
  1. Không dùng latency trung bình làm SLO; phải đo `p95`/`p99` để bắt được tail latency.
  2. Đánh giá hiệu quả model/RAG phải nhìn **cost / câu đúng** và chạy **eval quality gate** trong CI để chặn regression.
  3. Kết hợp 3 trụ cột **Metrics (Grafana/Prometheus) → Traces (Jaeger) → JSON Logs (`trace_id`)** giúp khoanh vùng nguyên nhân chậm/lỗi rất nhanh.
- Nếu đưa agent lên production thật, sẽ thêm các metric/alert: tỷ lệ lỗi `429` (rate limit) & `402` (cost guard), độ trễ kết nối Redis, và tỉ lệ fallback/empty retrieval của RAG.
