import os
import json
import uuid
from datetime import datetime, timezone
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from backend.agent import triage_agent
from backend.schemas import ApprovalDecision

app = FastAPI(title="OpsCopilot Autonomous SRE API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

SYSTEM_PROMPT = (
    "You are OpsCopilot, an expert SRE incident triage agent. "
    "Before diagnosing any alert, you MUST call fetch_recent_logs, "
    "check_recent_commits, and search_runbooks to gather complete evidence. "
    "Classify severity strictly: "
    "P1 = complete service outage, CrashLoopBackOff, checkout/auth failure, or data/TLS block; "
    "P2 = degraded latency with fallback, consumer lag, or isolated non-critical error."
)

SCENARIOS = {
    "db_pool": {
        "incident_id": "INC-101",
        "service": "payment-service",
        "alert": "500 Internal Server Error spike (48%) on /api/v1/checkout",
        "logs": [
            {"level": "ERROR", "message": "psycopg2.OperationalError: FATAL: remaining connection slots are reserved"},
            {"level": "ERROR", "message": "SQLAlchemy QueuePool limit of size 5 overflow 10 reached, connection timed out"},
        ],
        "commits": [
            {"hash": "a1b2c3d", "author": "dev@corp.io", "message": "refactor: remove connection pooling singleton in payment worker"},
        ],
    },
    "jwt_expired": {
        "incident_id": "INC-102",
        "service": "auth-service",
        "alert": "401 Unauthorized surge across all authenticated microservices",
        "logs": [
            {"level": "ERROR", "message": "jwt.exceptions.InvalidSignatureError: Signature verification failed"},
            {"level": "WARN", "message": "Auth middleware rejected 14,200 bearer tokens in last 2m"},
        ],
        "commits": [
            {"hash": "e4f5g6h", "author": "secops@corp.io", "message": "chore: rotate JWT_SECRET_KEY in auth-service without gateway sync"},
        ],
    },
    "bad_config": {
        "incident_id": "INC-103",
        "service": "notification-service",
        "alert": "Kubernetes CrashLoopBackOff on notification-service pods (0/4 ready)",
        "logs": [
            {"level": "FATAL", "message": "KeyError: 'SMTP_RELAY_HOST' missing from environment configuration"},
            {"level": "ERROR", "message": "Back-off restarting failed container notification-worker in pod"},
        ],
        "commits": [
            {"hash": "9i8j7k6", "author": "infra@corp.io", "message": "deploy: update Helm values.yaml for notification-service v2.4"},
        ],
    },
}


@app.get("/")
def health_check():
    return {"status": "ok", "service": "OpsCopilot SRE API"}


@app.post("/simulate")
def simulate_failure(scenario: str = "db_pool"):
    if scenario not in SCENARIOS:
        raise HTTPException(status_code=400, detail=f"Unknown scenario '{scenario}'. Valid: {list(SCENARIOS.keys())}")

    os.makedirs("data", exist_ok=True)
    now = datetime.now(timezone.utc).isoformat()
    item = SCENARIOS[scenario]

    logs = [{"timestamp": now, "service": item["service"], **l} for l in item["logs"]]
    commits = [{"timestamp": now, "service": item["service"], **c} for c in item["commits"]]

    with open("data/latest_logs.json", "w", encoding="utf-8") as f:
        json.dump(logs, f, indent=2)
    with open("data/latest_commits.json", "w", encoding="utf-8") as f:
        json.dump(commits, f, indent=2)

    meta = {
        "incident_id": item["incident_id"],
        "service": item["service"],
        "alert": item["alert"],
        "logs": logs,
        "commits": commits,
    }
    with open("data/active_incident.json", "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)

    return {"status": "simulated", "incident": meta}


@app.post("/triage")
def run_ai_triage():
    if not os.path.exists("data/active_incident.json"):
        simulate_failure("db_pool")

    with open("data/active_incident.json", "r", encoding="utf-8") as f:
        incident = json.load(f)

    thread_id = f"thread-{uuid.uuid4().hex[:8]}"
    config = {"configurable": {"thread_id": thread_id}}
    initial_state = {
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Alert {incident['incident_id']} on '{incident['service']}': {incident['alert']}"},
        ],
        "human_decision": None,
        "action_result": None,
    }

    output = triage_agent.invoke(initial_state, config=config)
    snapshot = triage_agent.get_state(config)
    awaiting = bool(snapshot.next and "remediate" in snapshot.next)

    return {
        "thread_id": thread_id,
        "incident": incident,
        "rca_report": output.get("rca_report"),
        "awaiting_approval": awaiting,
    }


@app.post("/approve")
def handle_human_approval(payload: ApprovalDecision):
    config = {"configurable": {"thread_id": payload.thread_id}}
    triage_agent.update_state(config, {"human_decision": payload.decision})
    final_state = triage_agent.invoke(None, config=config)
    return {
        "thread_id": payload.thread_id,
        "decision": payload.decision,
        "action_result": final_state.get("action_result"),
    }
