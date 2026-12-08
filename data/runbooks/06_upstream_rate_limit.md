# Runbook: Third-Party Payment Gateway 429 Rate Limit
- **Service**: payment-service
- **Symptoms**: `httpx.HTTPStatusError: Client error '429 Too Many Requests' for url 'https://stripe.com'`
- **Root Cause**: Retry loop running without exponential backoff during flash sale traffic.
- **Remediation**: Enable circuit breaker and deploy `tenacity` exponential backoff wrapper.