# Runbook: Python Worker OOMKilled (Exit Code 137)
- **Service**: report-generator
- **Symptoms**: `Container killed due to memory limit (2Gi) exceeded - Exit Code 137`
- **Root Cause**: Loading entire 5GB CSV export into Pandas DataFrame instead of streaming chunks.
- **Remediation**: Refactor export endpoint to use `chunksize=5000` generator streaming.