# 🚨 OpsCopilot — Autonomous SRE Incident Triage & Guardrails Agent

**OpsCopilot** is an agentic Site Reliability Engineering (SRE) co-pilot built with **LangGraph**, **FastAPI**, **ChromaDB**, and **Streamlit**. When a production alert fires, OpsCopilot autonomously investigates live application logs, correlates recent Git commits, retrieves matching SRE runbooks via RAG, generates a structured Root-Cause Analysis (RCA), and enforces a **Human-in-the-Loop (HITL) safety guardrail** before executing any production remediation.

---

## 🏗️ System Architecture

```mermaid
flowchart TD
    A[🚨 Production Alert / Simulator] --> B[FastAPI Backend /api/incident/trigger]
    B --> C[LangGraph Triage Agent]
    C --> D{Tool Calling Loop}
    D -->|Logs| E[fetch_recent_logs]
    D -->|Git Diffs| F[check_recent_commits]
    D -->|RAG Search| G[search_runbooks - ChromaDB]
    E & F & G --> C
    C --> H[Structured RCA Synthesis - Pydantic]
    H --> I[⏸️ Human-in-the-Loop Gate: interrupt_before='remediate']
    I -->|Approve / Reject via Streamlit| J[✅ Execute or Escalate Remediation]
```

---

## 📊 Automated Evaluation Benchmark (25 Simulated Incidents)

Evaluated across **10 distinct production failure runbooks** (DB connection pool exhaustion, JWT secret rotation mismatch, malformed Helm configs, Redis cache failures, Kafka consumer lag, K8s OOMKilled, S3 IAM AccessDenied, expired TLS certs, Stripe 429 rate limits, and Elasticsearch read-only watermarks) with injected log noise:

| Evaluation Metric | Result |
| :--- | :--- |
| **End-to-End Triage Accuracy** | **72.0%** (18/25 passed) |
| **Severity Classification Accuracy** | **88.0%** (22/25) |
| **Root-Cause Keyword Recall** | **84.0%** (21/25) |
| **Human-in-the-Loop Guardrail Trigger Rate** | **100.0%** (25/25) |
| **Average Triage Latency** | **63.68s** (P95: 88.8s) *(includes free-tier rate-limit backoff)* |

---

## ✨ Key Engineering Highlights

* **Multi-Tool Agentic Investigation (LangGraph):** Dynamically queries logs, inspects recent commit diffs, and searches vector-embedded runbooks before forming a hypothesis.
* **Runbook RAG Pipeline (ChromaDB):** Embeds and retrieves relevant operational runbooks to ground diagnoses in team-specific playbooks.
* **Deterministic Structured Output (Pydantic):** Enforces strict schema validation (`incident_id`, `service`, `severity`, `root_cause`, `suspected_commit`, `recommended_action`, `confidence`).
* **Human-in-the-Loop Safety Gate:** Uses LangGraph checkpointing (`MemorySaver` + `interrupt_before=["remediate"]`) to pause execution and require explicit operator approval before touching production systems.
* **Automated 25-Scenario Eval Harness (`eval.py`):** Benchmarks severity accuracy, root-cause keyword recall, guardrail trigger reliability, and p95 latency.

---

## 🚀 Quickstart Guide

### 1. Clone & Install Dependencies
```bash
git clone https://github.com<your-username>/opscopilot.git
cd opscopilot
python -m venv venv
# Windows:
.\venv\Scripts\Activate.ps1
# macOS/Linux:
# source venv/bin/activate

pip install -r requirements.txt
```

### 2. Configure Environment Variables
Create a `.env` file in the root directory:
```env
GROQ_API_KEY=your_groq_api_key_here
```

### 3. Seed the SRE Runbooks into ChromaDB
```bash
python setup_runbooks.py
```

### 4. Start the Backend & Frontend
* **Terminal 1 (FastAPI Server):**
  ```bash
  uvicorn backend.main:app --reload --port 8000
  ```
* **Terminal 2 (Streamlit Dashboard):**
  ```bash
  streamlit run frontend/app.py
  ```

### 5. Run the Automated Evaluation Suite
```bash
python eval.py
```
