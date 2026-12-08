# Runbook: Container Ephemeral Storage Full
- **Service**: media-processor
- **Symptoms**: `OSError: [Errno 28] No space left on device` during `/tmp` video transcoding.
- **Root Cause**: Temporary files not deleted in `finally:` block after failed uploads.
- **Remediation**: Clear `/tmp/*.mp4` artifacts and add cleanup context manager.