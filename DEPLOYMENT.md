# Deployment Information

## Public URL
https://your-agent.railway.app

## Platform
Railway (hoặc Render)

## Test Commands

### 1. Health Check (200)
```bash
curl -sS -o /dev/null -w '%{http_code}\n' "https://your-agent.railway.app/health"
```

### 2. Readiness Check (200)
```bash
curl -sS -o /dev/null -w '%{http_code}\n' "https://your-agent.railway.app/ready"
```

### 3. Auth Check — Missing Key (401)
```bash
curl -sS -o /dev/null -w '%{http_code}\n' -X POST "https://your-agent.railway.app/ask" \
  -H 'Content-Type: application/json' \
  -d '{"question":"Hello"}'
```

### 4. API Test — Valid Key (200)
```bash
curl -sS -o /dev/null -w '%{http_code}\n' -X POST "https://your-agent.railway.app/ask" \
  -H 'Content-Type: application/json' \
  -H "X-API-Key: $AGENT_API_KEY" \
  -d '{"question":"Hello"}'
```

## Environment Variables Set
- `PORT` (nền tảng tự cấp)
- `ENVIRONMENT=production`
- `REDIS_URL` (trỏ tới Redis service trên cloud)
- `AGENT_API_KEY` (đặt trên dashboard nền tảng)
- `RATE_LIMIT_PER_MINUTE=10`
- `DAILY_BUDGET_USD=1.0`

## Screenshots
- [Deployment dashboard](screenshots/dashboard.png)
- [Service running](screenshots/running.png)
- [Test results](screenshots/test.png)
