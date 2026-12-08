import streamlit as st
import requests
import uuid
import os
API_URL = os.getenv("API_URL", "https://onrender.com")

st.set_page_config(page_title="OpsCopilot — Incident Triage", page_icon="🚨", layout="wide")
st.title("🚨 OpsCopilot — Autonomous Incident Triage & HITL Guardrails")

col1, col2 = st.columns([1, 2])

with col1:
    st.subheader("1. Simulate Production Incident")
    scenario = st.selectbox(
        "Choose Failure Scenario",
        options=["db_pool", "jwt_expired", "bad_config"],
        format_func=lambda x: {
            "db_pool": "DB Connection Pool Exhaustion (payment-service)",
            "jwt_expired": "Expired JWT Signing Secret (auth-service)",
            "bad_config": "Malformed Env Config on Deploy (notification-service)"
        }[x]
    )

    if st.button("🔥 Trigger Incident & Run Agent", type="primary", use_container_width=True):
        with st.spinner("1/2 Generating failure logs & commit diffs..."):
            sim_res = requests.post(f"{API_URL}/simulate", json={"scenario": scenario}).json()
        
        alert_id = f"INC-{uuid.uuid4().hex[:6].upper()}"
        triage_payload = {
            "alert_id": alert_id,
            "service": sim_res["service"],
            "error_summary": sim_res["alert_summary"]
        }
        
        with st.spinner("2/2 Agent inspecting logs, Git commits, and runbooks..."):
            triage_res = requests.post(f"{API_URL}/triage", json=triage_payload).json()
            st.session_state["current_incident"] = triage_res
            st.session_state["final_outcome"] = None

with col2:
    st.subheader("2. Root-Cause Analysis & Human Approval Gate")
    
    if "current_incident" in st.session_state:
        data = st.session_state["current_incident"]
        rca = data["rca_report"]
        
        # Top metrics row
        m1, m2, m3 = st.columns(3)
        m1.metric("Incident ID", data["alert_id"])
        m2.metric("Severity", rca["severity"])
        m3.metric("Agent Confidence", f"{int(rca['confidence'] * 100)}%")
        
        st.error(f"**Root Cause:** {rca['root_cause']}")
        st.info(f"**Proposed Action:** {rca['recommended_action']}")
        
        with st.expander("🔍 Inspect Evidence Collected by Tools"):
            for item in rca["evidence"]:
                st.markdown(f"- {item}")

        st.divider()
        st.warning("⏸️ **Human-in-the-Loop Safety Gate:** Agent execution is paused. Approve to open P1 ticket / execute remediation.")
        
        btn_col1, btn_col2 = st.columns(2)
        with btn_col1:
            if st.button("✅ Approve & Execute Fix", type="primary", use_container_width=True):
                res = requests.post(f"{API_URL}/approve", json={"alert_id": data["alert_id"], "approved": True}).json()
                st.session_state["final_outcome"] = res["action_result"]
        with btn_col2:
            if st.button("❌ Reject Action", use_container_width=True):
                res = requests.post(f"{API_URL}/approve", json={"alert_id": data["alert_id"], "approved": False}).json()
                st.session_state["final_outcome"] = res["action_result"]

        if st.session_state.get("final_outcome"):
            st.success(st.session_state["final_outcome"])
    else:
        st.info("👈 Select a failure scenario on the left and click **Trigger Incident & Run Agent** to begin.")
