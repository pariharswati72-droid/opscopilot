import os

os.makedirs("data/runbooks", exist_ok=True)

runbooks = {
    "01_db_pool_exhaustion.md": """# Runbook: Database Connection Pool Exhaustion
- **Service**: payment-service, order-service
- **Symptoms**: `sqlalchemy.exc.TimeoutError: QueuePool limit of size 20 overflow 10 reached`
- **Root Cause**: Unclosed async DB sessions inside loops or missing `async with` context managers.
- **Remediation**: Roll back recent DB commits or flush idle connections; verify `pool_recycle=1800`.""",

    "02_expired_jwt_secret.md": """# Runbook: Expired or Mismatched JWT Signing Key
- **Service**: auth-service, api-gateway
- **Symptoms**: `jwt.exceptions.InvalidSignatureError: Signature verification failed` across all user requests.
- **Root Cause**: Secret rotation occurred in Vault/AWS Secrets Manager without restarting pods to reload env vars.
- **Remediation**: Trigger rolling restart of `auth-service` deployment to pick up new `JWT_SECRET_KEY`.""",

    "03_redis_cache_oom.md": """# Runbook: Redis Out-of-Memory (OOM) Eviction Storm
- **Service**: catalog-service, session-store
- **Symptoms**: `redis.exceptions.ResponseError: OOM command not allowed when used memory > 'maxmemory'`
- **Root Cause**: Unbounded cache keys stored without TTL (`EXPIRE`).
- **Remediation**: Set `maxmemory-policy allkeys-lru` and deploy hotfix adding TTL to session keys.""",

    "04_bad_env_config.md": """# Runbook: Missing or Malformed Environment Variable on Deploy
- **Service**: notification-service
- **Symptoms**: `pydantic_core._internal._validation.ValidationError: SMTP_PORT Input should be a valid integer`
- **Root Cause**: Recent Helm chart or `.env` deployment injected empty string for `SMTP_PORT`.
- **Remediation**: Revert config map commit and redeploy previous stable release tag.""",

    "05_kafka_consumer_lag.md": """# Runbook: Kafka Consumer Group Lag Spike
- **Service**: analytics-worker, billing-worker
- **Symptoms**: `CommitFailedError: Commit cannot be completed since the group has already rebalanced`
- **Root Cause**: Message processing exceeded `max.poll.interval.ms` (300s) due to slow downstream API.
- **Remediation**: Increase `max.poll.interval.ms` to 600000 or scale worker replicas from 2 to 6.""",

    "06_upstream_rate_limit.md": """# Runbook: Third-Party Payment Gateway 429 Rate Limit
- **Service**: payment-service
- **Symptoms**: `httpx.HTTPStatusError: Client error '429 Too Many Requests' for url 'https://stripe.com'`
- **Root Cause**: Retry loop running without exponential backoff during flash sale traffic.
- **Remediation**: Enable circuit breaker and deploy `tenacity` exponential backoff wrapper.""",

    "07_disk_space_full.md": """# Runbook: Container Ephemeral Storage Full
- **Service**: media-processor
- **Symptoms**: `OSError: [Errno 28] No space left on device` during `/tmp` video transcoding.
- **Root Cause**: Temporary files not deleted in `finally:` block after failed uploads.
- **Remediation**: Clear `/tmp/*.mp4` artifacts and add cleanup context manager.""",

    "08_dns_resolution_failure.md": """# Runbook: Internal Microservice DNS Resolution Failure
- **Service**: api-gateway
- **Symptoms**: `socket.gaierror: [Errno -2] Name or service not known: 'inventory-service.internal'`
- **Root Cause**: CoreDNS pod crashloop or typo in service discovery URL after migration.
- **Remediation**: Verify Kubernetes service DNS entry and restart CoreDNS pods.""",

    "09_ssl_cert_expired.md": """# Runbook: Internal mTLS / SSL Certificate Expiration
- **Service**: user-profile-service
- **Symptoms**: `ssl.SSLCertVerificationError: [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: certificate has expired`
- **Root Cause**: Cert-manager failed to auto-renew internal TLS certificate.
- **Remediation**: Force cert-manager renewal (`cmctl renew`) and reload ingress controller.""",

    "10_memory_leak_worker.md": """# Runbook: Python Worker OOMKilled (Exit Code 137)
- **Service**: report-generator
- **Symptoms**: `Container killed due to memory limit (2Gi) exceeded - Exit Code 137`
- **Root Cause**: Loading entire 5GB CSV export into Pandas DataFrame instead of streaming chunks.
- **Remediation**: Refactor export endpoint to use `chunksize=5000` generator streaming."""
}

for filename, content in runbooks.items():
    with open(f"data/runbooks/{filename}", "w") as f:
        f.write(content)

print("✅ Generated 10 runbooks in data/runbooks/")
