# Runbook: Database Connection Pool Exhaustion
- **Service**: payment-service, order-service
- **Symptoms**: `sqlalchemy.exc.TimeoutError: QueuePool limit of size 20 overflow 10 reached`
- **Root Cause**: Unclosed async DB sessions inside loops or missing `async with` context managers.
- **Remediation**: Roll back recent DB commits or flush idle connections; verify `pool_recycle=1800`.