from pydantic import BaseModel, Field
from typing import List, Optional

class LogEntry(BaseModel):
    timestamp: str
    service: str
    level: str
    trace_id: str
    message: str

class CommitEntry(BaseModel):
    commit_hash: str
    author: str
    message: str
    diff_summary: str

class SimulatedIncident(BaseModel):
    incident_id: str
    scenario: str
    service: str
    alert_summary: str
    logs: List[LogEntry]
    commits: List[CommitEntry]

class SimulateRequest(BaseModel):
    scenario: Optional[str] = Field(
        default=None,
        description="Choose 'db_pool', 'jwt_expired', 'bad_config', or leave blank for random"
    )
from typing import Literal  # Add Literal to your existing typing import at the top

class TriageRequest(BaseModel):
    alert_id: str = Field(default="INC-2026-01")
    service: str = Field(example="payment-service")
    error_summary: str = Field(example="High 503 error rate & SQLAlchemy QueuePool timeouts")

class RCAReport(BaseModel):
    severity: Literal["P1", "P2", "P3"] = Field(
        description="P1 = customer-facing outage, P2 = degraded performance, P3 = minor issue"
    )
    root_cause: str = Field(
        description="Exact technical explanation linking logs, commits, and runbooks"
    )
    confidence: float = Field(
        ge=0.0, le=1.0, description="Confidence score between 0.0 and 1.0"
    )
    evidence: List[str] = Field(
        description="Specific log errors, commit hashes, or runbook rules used to prove the root cause"
    )
    recommended_action: str = Field(
        description="Exact step-by-step fix or rollback action"
    )
