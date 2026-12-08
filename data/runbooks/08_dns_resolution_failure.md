# Runbook: Internal Microservice DNS Resolution Failure
- **Service**: api-gateway
- **Symptoms**: `socket.gaierror: [Errno -2] Name or service not known: 'inventory-service.internal'`
- **Root Cause**: CoreDNS pod crashloop or typo in service discovery URL after migration.
- **Remediation**: Verify Kubernetes service DNS entry and restart CoreDNS pods.