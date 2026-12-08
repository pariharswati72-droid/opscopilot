from fastapi import FastAPI
from pydantic import BaseModel
from backend.schemas import TriageRequest, SimulateRequest
from backend.simulator import generate_incident
from backend.agent import triage_agent

app = FastAPI(title="OpsCopilot Autonomous SRE API")

class ApprovalDecision(BaseModel):
    alert_id: str
    approved: bool  # True = user clicked Approve, False = user clicked Reject

@app.post("/simulate")
async def simulate_failure(req: SimulateRequest):
    """Generates a realistic simulated production incident."""
    return generate_incident(req.scenario)

@app.post("/triage")
async def run_ai_triage(req: TriageRequest):
    """Investigates the alert and PAUSES before taking high-risk actions."""
    config = {"configurable": {"thread_id": req.alert_id}}
    initial_state = {
        "messages": [
            {
              "Classify severity strictly using this rubric: "
"P1 = complete service outage, CrashLoopBackOff, checkout/auth failure, or data/TLS block; "
"P2 = degraded latency with fallback, background consumer lag, or isolated non-critical feature errors. "

              
                "role": "system",
                "content": (
                    "You are OpsCopilot, an expert SRE incident triage agent. "
                    "Before diagnosing any alert, you MUST call fetch_recent_logs, "
                    "check_recent_commits, and search_runbooks to gather complete evidence."
                )
            },
            {
                "role": "user",
                "content": f"Alert {req.alert_id} on '{req.service}': {req.error_summary}"
            }
        ],
        "human_decision": None,
        "action_result": None
    }
    
    # Runs until hitting 'interrupt_before=["remediate"]'
    result = triage_agent.invoke(initial_state, config=config)
    return {
        "status": "AWAITING_APPROVAL",
        "alert_id": req.alert_id,
        "rca_report": result["rca_report"]
    }

@app.post("/approve")
async def handle_human_approval(decision: ApprovalDecision):
    """Resumes the paused LangGraph thread after human clicks Approve or Reject."""
    config = {"configurable": {"thread_id": decision.alert_id}}
    
    # Inject the human's click into the saved graph state
    status_str = "APPROVED" if decision.approved else "REJECTED"
    triage_agent.update_state(config, {"human_decision": status_str})
    
    # Resume execution from the pause point!
    result = triage_agent.invoke(None, config=config)
    return {
        "status": "COMPLETED",
        "alert_id": decision.alert_id,
        "action_result": result["action_result"]
    }
