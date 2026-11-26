# Deployment Information

## Public URL
https://k5-l3b-day14-trantrungkien-2a202604014.onrender.com

## Platform
Render (Web Service - Docker, Root Directory: `06-lab-complete` + Render Key Value / Redis)

## Test Commands

### Health Check
```bash
curl -i https://k5-l3b-day14-trantrungkien-2a202604014.onrender.com/health
# Expected: 200 OK {"status":"ok","environment":"production"}
```

### Readiness Check
```bash
curl -i https://k5-l3b-day14-trantrungkien-2a202604014.onrender.com/ready
# Expected: 200 OK {"ready":true}
```

### API Test (without API key -> 401)
```bash
curl -i -X POST https://k5-l3b-day14-trantrungkien-2a202604014.onrender.com/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "Hello"}'
```

### API Test (with authentication -> 200)
```bash
curl -i -X POST https://k5-l3b-day14-trantrungkien-2a202604014.onrender.com/ask \
  -H "X-API-Key: YOUR_KEY" \
  -H "Content-Type: application/json" \
  -d '{"user_id": "test", "question": "Hello"}'
```

## Environment Variables Set
- `PORT`
- `ENVIRONMENT`
- `REDIS_URL`
- `AGENT_API_KEY`
- `RATE_LIMIT_PER_MINUTE`
- `DAILY_BUDGET_USD`

## Screenshots
- [Deployment dashboard](screenshots/dashboard.png)
- [Service running](screenshots/running.png)
- [Test results](screenshots/test.png)
