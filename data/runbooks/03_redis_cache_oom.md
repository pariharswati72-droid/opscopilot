# Runbook: Redis Out-of-Memory (OOM) Eviction Storm
- **Service**: catalog-service, session-store
- **Symptoms**: `redis.exceptions.ResponseError: OOM command not allowed when used memory > 'maxmemory'`
- **Root Cause**: Unbounded cache keys stored without TTL (`EXPIRE`).
- **Remediation**: Set `maxmemory-policy allkeys-lru` and deploy hotfix adding TTL to session keys.