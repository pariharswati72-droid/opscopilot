import os
import shutil
from langchain_core.documents import Document
from langchain_chroma import Chroma
from langchain_huggingface import HuggingFaceEmbeddings

CHROMA_DIR = "chroma_db"

RUNBOOKS = [
    Document(
        page_content=(
            "RUNBOOK-01: Database Connection Pool Exhaustion (payment-service)\n"
            "Symptoms: psycopg2 OperationalError remaining connection slots reserved, SQLAlchemy QueuePool limit reached, 500 errors on checkout.\n"
            "Root Cause: Unclosed DB sessions or broken connection pool singleton in recent deployment.\n"
            "Remediation: Roll back offending payment-service commit and restart PgBouncer connection pool."
        ),
        metadata={"runbook_id": "RB-01", "service": "payment-service"},
    ),
    Document(
        page_content=(
            "RUNBOOK-02: JWT Secret Rotation Mismatch (auth-service)\n"
            "Symptoms: 401 Unauthorized surge, jwt.exceptions.InvalidSignatureError across API gateway.\n"
            "Root Cause: JWT_SECRET_KEY rotated in auth-service without synchronizing API gateway public/secret keys.\n"
            "Remediation: Synchronize JWT_SECRET_KEY across auth-service and API gateway secrets, then rolling-restart gateway pods."
        ),
        metadata={"runbook_id": "RB-02", "service": "auth-service"},
    ),
    Document(
        page_content=(
            "RUNBOOK-03: Malformed Helm Environment Configuration (notification-service)\n"
            "Symptoms: Kubernetes CrashLoopBackOff, KeyError SMTP_RELAY_HOST missing on startup.\n"
            "Root Cause: Helm values.yaml update omitted required SMTP_RELAY_HOST environment variable.\n"
            "Remediation: Revert Helm release to previous revision (helm rollback notification-service) and restore SMTP_RELAY_HOST."
        ),
        metadata={"runbook_id": "RB-03", "service": "notification-service"},
    ),
]


def seed():
    if os.path.exists(CHROMA_DIR):
        shutil.rmtree(CHROMA_DIR)
    embeddings = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")
    Chroma.from_documents(documents=RUNBOOKS, embedding=embeddings, persist_directory=CHROMA_DIR)
    print(f"Seeded {len(RUNBOOKS)} SRE runbooks into {CHROMA_DIR}/")


if __name__ == "__main__":
    seed()
