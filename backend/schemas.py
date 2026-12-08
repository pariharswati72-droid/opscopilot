from typing import Literal
from pydantic import BaseModel, Field


class RCAReport(BaseModel):
    incident_id: str = Field(description="Unique incident identifier, e.g., INC-101")
    service: str = Field(description="Affected microservice name")
    severity: Literal["P1", "P2", "P3"] = Field(description="Incident severity level")
    root_cause: str = Field(description="Concise technical root cause")
    suspected_commit: str = Field(description="Suspected Git commit hash or 'None'")
    recommended_action: str = Field(description="Concrete remediation command or step")
    confidence: float = Field(ge=0.0, le=1.0, description="Confidence score between 0 and 1")


class ApprovalDecision(BaseModel):
    thread_id: str
    decision: Literal["approve", "reject"]
