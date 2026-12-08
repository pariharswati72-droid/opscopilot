import json
import glob
import os
import chromadb
from langchain_core.tools import tool

# 1. Initialize local ChromaDB vector store and index your 10 runbooks
chroma_client = chromadb.Client()
runbook_collection = chroma_client.get_or_create_collection(name="engineering_runbooks")

def index_runbooks():
    files = glob.glob("data/runbooks/*.md")
    for idx, filepath in enumerate(files):
        with open(filepath, "r", encoding="utf-8") as f:
            runbook_collection.upsert(
                documents=[f.read()],
                ids=[f"runbook-{idx}"],
                metadatas=[{"source": os.path.basename(filepath)}]
            )

index_runbooks()

# 2. Define the 3 concrete tools for the LLM
@tool
def fetch_recent_logs(service: str) -> str:
    """Fetches the latest application error logs for a specific microservice."""
    if not os.path.exists("data/latest_logs.json"):
        return "No logs found. Run POST /simulate first."
    with open("data/latest_logs.json", "r", encoding="utf-8") as f:
        logs = json.load(f)
    service_logs = [log for log in logs if log["service"] == service]
    return json.dumps(service_logs, indent=2) if service_logs else f"No recent logs for {service}."

@tool
def check_recent_commits(service: str) -> str:
    """Checks recent Git commits and code diffs deployed to a microservice."""
    if not os.path.exists("data/latest_commits.json"):
        return "No commit history found."
    with open("data/latest_commits.json", "r", encoding="utf-8") as f:
        commits = json.load(f)
    service_commits = [c for c in commits if c.get("service") == service]
    return json.dumps(service_commits, indent=2) if service_commits else f"No recent commits for {service}."

@tool
def search_runbooks(error_symptom: str) -> str:
    """Searches internal engineering runbooks using semantic search to find known root causes and fixes."""
    results = runbook_collection.query(query_texts=[error_symptom], n_results=2)
    if not results["documents"] or not results["documents"][0]:
        return "No matching runbooks found."
    return "\n\n---\n\n".join(results["documents"][0])
TOOLS = [fetch_recent_logs, check_recent_commits, search_runbooks]
