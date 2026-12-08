import os
import json
import random
from datetime import datetime, timezone

INCIDENT_SCENARIOS = {
    "db_pool": {
        "service": "payment-service",
        "alert_summary": "High 503 error rate & SQLAlchemy QueuePool timeouts",
        "logs": [
            {"level": "WARNING", "trace_id": "req-8812", "message": "Connection pool usage at 90% (18/20 active)"},
            {"level": "ERROR", "trace_id": "req-8815", "message": "sqlalchemy.exc.TimeoutError: QueuePool limit of size 20 overflow 10 reached, connection timed out, timeout 30.00"},
            {"level": "CRITICAL", "trace_id": "req-8819", "message": "POST /api/v1/checkout failed with 503 Service Unavailable"}
        ],
        "commits": [
            {
                "commit_hash": "9f8e7d6",
                "author": "junior-dev",
                "message": "feat: add batch payout processor",
                "diff_summary": "Created AsyncSession() inside loop in payout.py without 'async with' close block."
            }
        ]
    },
    "jwt_expired": {
        "service": "auth-service",
        "alert_summary": "Spike in 401 Unauthorized errors across all authenticated endpoints",
        "logs": [
            {"level": "ERROR", "trace_id": "req-4401", "message": "jwt.exceptions.InvalidSignatureError: Signature verification failed"},
            {"level": "ERROR", "trace_id": "req-4402", "message": "GET /api/v1/me rejected: token signature mismatch"}
        ],
        "commits": [
            {
                "commit_hash": "3c2b1a0",
                "author": "devops-bot",
                "message": "chore: rotate Vault JWT_SECRET_KEY",
                "diff_summary": "Updated secret in Vault; deployment pods not restarted."
            }
        ]
    },
    "bad_config": {
        "service": "notification-service",
        "alert_summary": "Pod CrashLoopBackOff immediately after v2.4.1 release",
        "logs": [
            {"level": "CRITICAL", "trace_id": "boot-001", "message": "pydantic_core._internal._validation.ValidationError: 1 validation error for Settings\nSMTP_PORT\n  Input should be a valid integer, unable to parse string as an integer [type=int_parsing, input_value='', input_type=str]"}
        ],
        "commits": [
            {
                "commit_hash": "7a6b5c4",
                "author": "release-eng",
                "message": "deploy: update helm values for v2.4.1",
                "diff_summary": "Overwrote SMTP_PORT with empty string in values-prod.yaml."
            }
        ]
    }
}

def generate_incident(scenario_key: str | None = None) -> dict:
    if not scenario_key or scenario_key not in INCIDENT_SCENARIOS:
        scenario_key = random.choice(list(INCIDENT_SCENARIOS.keys()))
    
    scenario = INCIDENT_SCENARIOS[scenario_key]
    now = datetime.now(timezone.utc).isoformat()
    
    enriched_logs = [
        {"timestamp": now, "service": scenario["service"], **log}
        for log in scenario["logs"]
    ]
    
    enriched_commits = [
        {"timestamp": now, "service": scenario["service"], **commit}
        for commit in scenario["commits"]
    ]
    
    os.makedirs("data", exist_ok=True)
    with open("data/latest_logs.json", "w", encoding="utf-8") as f:
        json.dump(enriched_logs, f, indent=2)
    with open("data/latest_commits.json", "w", encoding="utf-8") as f:
        json.dump(enriched_commits, f, indent=2)
    
    return {
        "incident_id": f"INC-{random.randint(1000, 9999)}",
        "scenario": scenario_key,
        "service": scenario["service"],
        "alert_summary": scenario["alert_summary"],
        "logs": enriched_logs,
        "commits": enriched_commits
    }
