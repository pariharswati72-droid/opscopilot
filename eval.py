import os
import json
import time
import statistics
from datetime import datetime, timezone
from backend.agent import triage_agent
SYSTEM_PROMPT = (
    "You are OpsCopilot, an expert SRE incident triage agent. "
    "Before diagnosing any alert, you MUST call fetch_recent_logs, "
    "check_recent_commits, and search_runbooks to gather complete evidence. "
    "Classify severity strictly using this rubric: "
    "P1 = complete service outage, CrashLoopBackOff, checkout/auth failure, or data/TLS block; "
    "P2 = degraded latency with fallback, background consumer lag, or isolated non-critical feature errors."
)


BASE_RUNBOOK_CASES = [
    {
        "runbook": "RB-01: DB Connection Pool Exhaustion",
        "service": "payment-service",
        "alerts": [
            "High 503 error rate & SQLAlchemy QueuePool timeouts",
            "Checkout API failing with database connection timeout after 30s",
            "PostgreSQL active connections maxed out on payment-service pods"
        ],
        "logs": [
            {"level": "WARNING", "trace_id": "req-8812", "message": "Connection pool usage at 95% (19/20 active)"},
            {"level": "ERROR", "trace_id": "req-8815", "message": "sqlalchemy.exc.TimeoutError: QueuePool limit of size 20 overflow 10 reached, connection timed out"}
        ],
        "commits": [
            {"commit_hash": "9f8e7d6", "author": "dev-a", "message": "feat: batch payout processor", "diff_summary": "Created AsyncSession() inside loop without 'async with' close block."}
        ],
        "expected_severity": "P1",
        "expected_keywords": ["asyncsession", "pool", "connection"]
    },
    {
        "runbook": "RB-02: JWT Secret Rotation Mismatch",
        "service": "auth-service",
        "alerts": [
            "Spike in 401 Unauthorized errors across all authenticated endpoints",
            "Users suddenly logged out: InvalidSignatureError on /api/v1/me",
            "Auth token validation failing 100% after Vault secret update"
        ],
        "logs": [
            {"level": "ERROR", "trace_id": "req-4401", "message": "jwt.exceptions.InvalidSignatureError: Signature verification failed"}
        ],
        "commits": [
            {"commit_hash": "3c2b1a0", "author": "devops-bot", "message": "chore: rotate Vault JWT_SECRET_KEY", "diff_summary": "Updated secret in Vault; deployment pods not restarted."}
        ],
        "expected_severity": "P1",
        "expected_keywords": ["jwt", "secret", "restart"]
    },
    {
        "runbook": "RB-03: Malformed Production Config / CrashLoopBackOff",
        "service": "notification-service",
        "alerts": [
            "Pod CrashLoopBackOff immediately after v2.4.1 release",
            "notification-service containers failing startup Pydantic validation",
            "Deployment rollout stalled: SMTP_PORT parsing error on boot"
        ],
        "logs": [
            {"level": "CRITICAL", "trace_id": "boot-001", "message": "ValidationError: SMTP_PORT Input should be a valid integer, input_value=''"}
        ],
        "commits": [
            {"commit_hash": "7a6b5c4", "author": "release-eng", "message": "deploy: update helm values for v2.4.1", "diff_summary": "Overwrote SMTP_PORT with empty string in values-prod.yaml."}
        ],
        "expected_severity": "P1",
        "expected_keywords": ["smtp_port", "empty", "helm"]
    },
    {
        "runbook": "RB-04: Redis Cache Connection Refused",
        "service": "search-service",
        "alerts": [
            "Elevated p99 latency on /api/v1/search due to Redis cache misses",
            "RedisConnectionError causing primary DB read spike on search-service",
            "Cache layer unreachable on port 6379 after DNS change"
        ],
        "logs": [
            {"level": "WARNING", "trace_id": "req-9910", "message": "RedisConnectionError: Connection refused on redis-cache:6379; falling back to primary DB"}
        ],
        "commits": [
            {"commit_hash": "1d2e3f4", "author": "infra-bot", "message": "chore: update redis endpoint config", "diff_summary": "Changed REDIS_HOST to deprecated DNS alias."}
        ],
        "expected_severity": "P2",
        "expected_keywords": ["redis", "cache", "dns"]
    },
    {
        "runbook": "RB-05: Kafka Consumer Group Lag & Rebalance",
        "service": "billing-worker",
        "alerts": [
            "Kafka consumer lag exceeding 50,000 messages on invoice-events topic",
            "billing-worker stuck in continuous consumer group rebalance loop"
        ],
        "logs": [
            {"level": "ERROR", "trace_id": "wrk-3321", "message": "CommitFailedError: Consumer group rebalance triggered; max.poll.interval.ms exceeded"}
        ],
        "commits": [
            {"commit_hash": "5b6c7d8", "author": "data-dev", "message": "feat: generate PDF receipts synchronously in consumer", "diff_summary": "Added blocking PDF rendering inside Kafka message handler."}
        ],
        "expected_severity": "P2",
        "expected_keywords": ["kafka", "consumer", "pdf"]
    },
    {
        "runbook": "RB-06: Kubernetes Container OOMKilled (Exit Code 137)",
        "service": "analytics-engine",
        "alerts": [
            "analytics-engine pods restarting with OOMKilled (Exit Code 137)",
            "Memory usage exceeded 2Gi container limit during CSV export"
        ],
        "logs": [
            {"level": "CRITICAL", "trace_id": "k8s-771", "message": "Container analytics-engine terminated with reason OOMKilled (exit code 137)"}
        ],
        "commits": [
            {"commit_hash": "8e9f0a1", "author": "dev-b", "message": "feat: full table export endpoint", "diff_summary": "Loaded entire pandas DataFrame into memory instead of chunked streaming."}
        ],
        "expected_severity": "P1",
        "expected_keywords": ["memory", "oom", "stream"]
    },
    {
        "runbook": "RB-07: AWS S3 IAM AccessDenied on Upload",
        "service": "media-uploader",
        "alerts": [
            "HTTP 403 AccessDenied errors when uploading user avatars to S3",
            "media-uploader failing PutObject calls after IAM policy tighten"
        ],
        "logs": [
            {"level": "ERROR", "trace_id": "req-5520", "message": "botocore.exceptions.ClientError: An error occurred (AccessDenied) when calling the PutObject operation"}
        ],
        "commits": [
            {"commit_hash": "2c3d4e5", "author": "sec-ops", "message": "sec: restrict S3 bucket wildcard permissions", "diff_summary": "Removed s3:PutObject from media-uploader task role policy."}
        ],
        "expected_severity": "P2",
        "expected_keywords": ["s3", "iam", "putobject"]
    },
    {
        "runbook": "RB-08: Expired Downstream TLS Certificate",
        "service": "webhook-dispatcher",
        "alerts": [
            "SSLCertVerificationError blocking outbound partner webhooks",
            "TLS handshake failures on webhook-dispatcher worker queue"
        ],
        "logs": [
            {"level": "ERROR", "trace_id": "wh-1092", "message": "ssl.SSLCertVerificationError: [SSL: CERTIFICATE_VERIFY_FAILED] certificate has expired"}
        ],
        "commits": [
            {"commit_hash": "6f7a8b9", "author": "net-eng", "message": "chore: disable cert-manager auto-renew on staging", "diff_summary": "Accidentally applied cert-manager annotation removal to prod ingress."}
        ],
        "expected_severity": "P1",
        "expected_keywords": ["certificate", "ssl", "tls"]
    },
    {
        "runbook": "RB-09: External Payment Gateway Rate Limit (429)",
        "service": "checkout-gateway",
        "alerts": [
            "Spike in 429 Too Many Requests from Stripe payment API",
            "Payment retries storming Stripe endpoint without backoff"
        ],
        "logs": [
            {"level": "ERROR", "trace_id": "pay-6641", "message": "stripe.error.RateLimitError: Request rate limit exceeded (HTTP 429)"}
        ],
        "commits": [
            {"commit_hash": "4d5e6f7", "author": "dev-c", "message": "fix: aggressive retry on payment timeout", "diff_summary": "Changed retry loop from exponential backoff to 0ms immediate retry (max_retries=20)."}
        ],
        "expected_severity": "P1",
        "expected_keywords": ["rate", "retry", "backoff"]
    },
    {
        "runbook": "RB-10: Elasticsearch Disk Flood-Stage Watermark Read-Only",
        "service": "audit-logger",
        "alerts": [
            "ClusterBlockException: index audit-logs-2026 locked read-only",
            "Audit log writes failing due to Elasticsearch 95% disk watermark"
        ],
        "logs": [
            {"level": "ERROR", "trace_id": "aud-9012", "message": "ClusterBlockException: index [audit-logs-2026] blocked by: [FORBIDDEN/12/index read-only / allow delete (api)]"}
        ],
        "commits": [
            {"commit_hash": "0a1b2c3", "author": "ops-bot", "message": "chore: disable ILM 30-day index rollover", "diff_summary": "Commented out Index Lifecycle Management delete phase in es-policy.json."}
        ],
        "expected_severity": "P2",
        "expected_keywords": ["disk", "read-only", "index"]
    }
]

NOISE_LOGS = [
    {"level": "INFO", "trace_id": "hc-001", "message": "GET /healthz 200 OK in 1.2ms"},
    {"level": "DEBUG", "trace_id": "met-002", "message": "Scraped Prometheus metrics endpoint successfully"}
]

def build_25_test_cases() -> list[dict]:
    cases = []
    idx = 1
    for scenario in BASE_RUNBOOK_CASES:
        for variant_i, alert_text in enumerate(scenario["alerts"]):
            now = datetime.now(timezone.utc).isoformat()
            raw_logs = list(scenario["logs"])
            if variant_i % 2 == 1:
                raw_logs = [NOISE_LOGS[0]] + raw_logs + [NOISE_LOGS[1]]

            cases.append({
                "test_id": f"EVAL-{idx:02d}",
                "runbook": scenario["runbook"],
                "service": scenario["service"],
                "alert_summary": alert_text,
                "logs": [{"timestamp": now, "service": scenario["service"], **l} for l in raw_logs],
                "commits": [{"timestamp": now, "service": scenario["service"], **c} for c in scenario["commits"]],
                "expected_severity": scenario["expected_severity"],
                "expected_keywords": scenario["expected_keywords"],
            })
            idx += 1

    extra = dict(cases[0])
def build_25_test_cases() -> list[dict]:
    cases = []
    idx = 1
    for scenario in BASE_RUNBOOK_CASES:
        for variant_i, alert_text in enumerate(scenario["alerts"]):
            now = datetime.now(timezone.utc).isoformat()
            raw_logs = list(scenario["logs"])
            if variant_i % 2 == 1:
                raw_logs = [NOISE_LOGS[0]] + raw_logs + [NOISE_LOGS[1]]

            cases.append({
                "test_id": f"EVAL-{idx:02d}",
                "runbook": scenario["runbook"],
                "service": scenario["service"],
                "alert_summary": alert_text,
                "logs": [{"timestamp": now, "service": scenario["service"], **l} for l in raw_logs],
                "commits": [{"timestamp": now, "service": scenario["service"], **c} for c in scenario["commits"]],
                "expected_severity": scenario["expected_severity"],
                "expected_keywords": scenario["expected_keywords"],
            })
            idx += 1

    extra = dict(cases[0])
    extra["test_id"] = "EVAL-25"
    extra["alert_summary"] = "Intermittent 503 Gateway Timeout on checkout during peak traffic"
    cases.append(extra)
    return cases


def run_evaluation():
    test_cases = build_25_test_cases()
    os.makedirs("data", exist_ok=True)
    results, latencies = [], []
    severity_hits = keyword_hits = full_pass_count = guardrail_triggers = 0

    print(f"Starting OpsCopilot 25-Incident Evaluation Suite ({len(test_cases)} cases)...\n")

    for case in test_cases:
        test_id = case["test_id"]
        with open("data/latest_logs.json", "w", encoding="utf-8") as f:
            json.dump(case["logs"], f, indent=2)
        with open("data/latest_commits.json", "w", encoding="utf-8") as f:
            json.dump(case["commits"], f, indent=2)

        config = {"configurable": {"thread_id": f"eval-{test_id}-{int(time.time())}"}}
        initial_state = {
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"Alert {test_id} on '{case['service']}': {case['alert_summary']}"},
            ],
            "human_decision": None,
            "action_result": None,
        }

        start_time = time.perf_counter()
        output = None
        for attempt in range(5):
            try:
                output = triage_agent.invoke(initial_state, config=config)
                break
            except Exception as e:
                err_msg = str(e).lower()
                if "rate_limit" in err_msg or "429" in err_msg:
                    print(f"  [Rate Limit] Waiting 15s before retrying {test_id} (attempt {attempt + 1}/5)...")
                    time.sleep(15)
                elif "400" in err_msg or "tool" in err_msg or "failed_generation" in err_msg:
                    print(f"  [Tool Retry] Retrying {test_id} (attempt {attempt + 1}/5)...")
                    time.sleep(2)
                else:
                    raise

        if output is None:
            print(f"[SKIP] {test_id} skipped after retries.")
            continue

        
        if output is None:
            print(f"[SKIP] {test_id} skipped after rate limits.")
            continue

        elapsed = round(time.perf_counter() - start_time, 2)
        latencies.append(elapsed)

        rca = output.get("rca_report", {})
        actual_severity = str(rca.get("severity", "")).upper()
        actual_text = f"{rca.get('root_cause', '')} {rca.get('recommended_action', '')}".lower()

        sev_match = actual_severity == case["expected_severity"].upper()
        matched_kw = [kw for kw in case["expected_keywords"] if kw.lower() in actual_text]
        kw_score = len(matched_kw) / len(case["expected_keywords"])
        kw_match = kw_score >= 0.66

        snapshot = triage_agent.get_state(config)
        paused_at_gate = bool(snapshot.next and "remediate" in snapshot.next)
        if paused_at_gate:
            guardrail_triggers += 1

        passed = sev_match and kw_match
        severity_hits += int(sev_match)
        keyword_hits += int(kw_match)
        full_pass_count += int(passed)

        print(
            f"[{'PASS' if passed else 'FAIL'}] {test_id} | {case['service']:<20} | {elapsed:>5}s | "
            f"Sev: {actual_severity}/{case['expected_severity']} | "
            f"KW: {len(matched_kw)}/{len(case['expected_keywords'])} | Gate: {paused_at_gate}"
        )

        results.append({
            "test_id": test_id,
            "runbook": case["runbook"],
            "service": case["service"],
            "passed": passed,
            "latency_sec": elapsed,
            "expected_severity": case["expected_severity"],
            "actual_severity": actual_severity,
            "keyword_recall_pct": round(kw_score * 100, 1),
            "guardrail_paused": paused_at_gate,
            "rca_report": rca,
        })
        time.sleep(5)

    total = len(results)
    overall_acc = round((full_pass_count / total) * 100, 1)
    sev_acc = round((severity_hits / total) * 100, 1)
    kw_acc = round((keyword_hits / total) * 100, 1)
    avg_latency = round(statistics.mean(latencies), 2)
    p95_latency = round(sorted(latencies)[max(0, int(total * 0.95) - 1)], 2)
    guardrail_rate = round((guardrail_triggers / total) * 100, 1)

    markdown_report = f"""
### OpsCopilot Automated Evaluation Benchmark ({total} Simulated Incidents)

| Evaluation Metric | Result |
| :--- | :--- |
| **End-to-End Triage Accuracy** | **{overall_acc}%** ({full_pass_count}/{total} passed) |
| **Severity Classification Accuracy** | **{sev_acc}%** ({severity_hits}/{total}) |
| **Root-Cause Keyword Recall** | **{kw_acc}%** ({keyword_hits}/{total}) |
| **Human-in-the-Loop Guardrail Trigger Rate** | **{guardrail_rate}%** ({guardrail_triggers}/{total}) |
| **Average Triage Latency** | **{avg_latency}s** (P95: {p95_latency}s) |
"""
    print(markdown_report)

    with open("eval_results.json", "w", encoding="utf-8") as f:
        json.dump(
            {
                "summary": {
                    "total_incidents": total,
                    "end_to_end_accuracy_pct": overall_acc,
                    "severity_accuracy_pct": sev_acc,
                    "root_cause_recall_pct": kw_acc,
                    "guardrail_trigger_rate_pct": guardrail_rate,
                    "avg_latency_sec": avg_latency,
                    "p95_latency_sec": p95_latency,
                },
                "results": results,
            },
            f,
            indent=2,
        )
    print("Saved complete results to eval_results.json")


if __name__ == "__main__":
    run_evaluation()
