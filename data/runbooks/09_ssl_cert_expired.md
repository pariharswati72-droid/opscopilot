# Runbook: Internal mTLS / SSL Certificate Expiration
- **Service**: user-profile-service
- **Symptoms**: `ssl.SSLCertVerificationError: [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: certificate has expired`
- **Root Cause**: Cert-manager failed to auto-renew internal TLS certificate.
- **Remediation**: Force cert-manager renewal (`cmctl renew`) and reload ingress controller.