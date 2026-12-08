# Runbook: Missing or Malformed Environment Variable on Deploy
- **Service**: notification-service
- **Symptoms**: `pydantic_core._internal._validation.ValidationError: SMTP_PORT Input should be a valid integer`
- **Root Cause**: Recent Helm chart or `.env` deployment injected empty string for `SMTP_PORT`.
- **Remediation**: Revert config map commit and redeploy previous stable release tag.