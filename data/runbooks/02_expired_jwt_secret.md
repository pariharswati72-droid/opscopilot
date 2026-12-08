# Runbook: Expired or Mismatched JWT Signing Key
- **Service**: auth-service, api-gateway
- **Symptoms**: `jwt.exceptions.InvalidSignatureError: Signature verification failed` across all user requests.
- **Root Cause**: Secret rotation occurred in Vault/AWS Secrets Manager without restarting pods to reload env vars.
- **Remediation**: Trigger rolling restart of `auth-service` deployment to pick up new `JWT_SECRET_KEY`.