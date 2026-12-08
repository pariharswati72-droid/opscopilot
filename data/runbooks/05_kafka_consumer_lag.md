# Runbook: Kafka Consumer Group Lag Spike
- **Service**: analytics-worker, billing-worker
- **Symptoms**: `CommitFailedError: Commit cannot be completed since the group has already rebalanced`
- **Root Cause**: Message processing exceeded `max.poll.interval.ms` (300s) due to slow downstream API.
- **Remediation**: Increase `max.poll.interval.ms` to 600000 or scale worker replicas from 2 to 6.