import os
import json
from langchain_core.tools import tool
from langchain_chroma import Chroma
from langchain_huggingface import HuggingFaceEmbeddings

CHROMA_DIR = "chroma_db"
_embeddings = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")


@tool
def fetch_recent_logs() -> str:
    """Fetch the latest production error logs for the active incident."""
    path = os.path.join("data", "latest_logs.json")
    if not os.path.exists(path):
        return "No recent error logs found."
    with open(path, "r", encoding="utf-8") as f:
        return json.dumps(json.load(f), indent=2)


@tool
def check_recent_commits() -> str:
    """Check recent Git commits and deployment diffs for the affected service."""
    path = os.path.join("data", "latest_commits.json")
    if not os.path.exists(path):
        return "No recent commits found."
    with open(path, "r", encoding="utf-8") as f:
        return json.dumps(json.load(f), indent=2)


@tool
def search_runbooks(query: str) -> str:
    """Search SRE operational runbooks via semantic vector search for remediation steps."""
    if not os.path.exists(CHROMA_DIR):
        return "Runbook vector store not initialized. Run setup_runbooks.py first."
    db = Chroma(persist_directory=CHROMA_DIR, embedding_function=_embeddings)
    docs = db.similarity_search(query, k=2)
    if not docs:
        return "No matching runbooks found."
    return "\n\n---\n\n".join(d.page_content for d in docs)


TOOLS = [fetch_recent_logs, check_recent_commits, search_runbooks]
