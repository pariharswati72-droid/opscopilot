import os
import requests
import streamlit as st

API_URL = os.getenv("API_URL", "https://onrender.com").rstrip("/")

st.set_page_config(page_title="OpsCopilot SRE Agent", page_icon="🚨", layout="wide")
st.title("🚨 OpsCopilot — Autonomous Incident Triage & Guardrails")
st.caption("Multi-Tool LangGraph SRE Agent with ChromaDB Runbook RAG & Human-in-the-Loop Remediation Gate")

if "sim_data" not in st.session_state:
    st.session_state.sim_data = None
if "triage_data" not in st.session_state:
    st.session_state.triage_data = None
if "final_action" not in st.session_state:
    st.session_state.final_action = None

col_left, col_right = st.columns([1, 2], gap="large")

with col_left:
    st.subheader("1. Simulate Production Alert")
    scenario_map = {
        "DB Connection Pool Exhaustion (payment-service)": "db_pool",
        "JWT Secret Rotation Mismatch (auth-service)": "jwt_expired",
        "Bad Helm Config CrashLoopBackOff (notification-service)": "bad_config",
    }
    choice = st.selectbox("Select Failure Scenario", list(scenario_map.keys()))

    if st.button("🚨 Trigger Incident & Run Agent", type="primary", use_container_width=True):
        st.session_state.final_action = None
        with st.spinner("Simulating failure & running OpsCopilot agent (may take ~45s if Render was sleeping)..."):
            try:
                sim_res = requests.post(
                    f"{API_URL}/simulate",
                    params={"scenario": scenario_map[choice]},
                    timeout=90,
                )
                if not sim_res.ok:
                    st.error(f"Simulate error ({sim_res.status_code}): {sim_res.text[:300]}")
                    st.stop()
                st.session_state.sim_data = sim_res.json()

                triage_res = requests.post(f"{API_URL}/triage", timeout=90)
                if not triage_res.ok:
                    st.error(f"Triage error ({triage_res.status_code}): {triage_res.text[:300]}")
                    st.stop()
                st.session_state.triage_data = triage_res.json()
            except Exception as e:
                st.error(f"Connection failed: {e}")
                st.stop()

with col_right:
    st.subheader("2. Root-Cause Analysis & Safety Gate")
    data = st.session_state.triage_data
    sim = st.session_state.sim_data or {}

    if not data:
        st.info("Select an incident scenario on the left and click **Trigger Incident & Run Agent**.")
    else:
        rca = data.get("rca_report", data)
        inc = sim.get("incident", sim)

        m1, m2, m3 = st.columns(3)
        m1.metric("Incident ID", rca.get("incident_id", inc.get("incident_id", "INC-001")))
        m2.metric("Severity", rca.get("severity", "P1"))
        m3.metric("Confidence", f"{int(float(rca.get('confidence', 0.9)) * 100)}%")

        st.markdown(f"**Affected Service:** `{rca.get('service', 'unknown')}` | **Suspected Commit:** `{rca.get('suspected_commit', 'N/A')}`")
        st.error(f"**Root Cause:** {rca.get('root_cause', 'See details')}")
        st.success(f"**Recommended Action:** {rca.get('recommended_action', 'See details')}")

        if inc:
            with st.expander("🔍 Inspect Evidence Collected by Tools"):
                if "logs" in inc:
                    st.markdown("**Recent Logs**")
                    st.json(inc["logs"])
                if "commits" in inc:
                    st.markdown("**Recent Commits**")
                    st.json(inc["commits"])

        if data.get("awaiting_approval", True) and not st.session_state.final_action:
            st.warning("⚠️ **Human-in-the-Loop Guardrail Active:** Agent paused prior to executing production remediation.")
            b1, b2 = st.columns(2)
            if b1.button("✅ Approve & Execute Fix", type="primary", use_container_width=True):
                r = requests.post(
                    f"{API_URL}/approve",
                    json={"thread_id": data["thread_id"], "decision": "approve"},
                    timeout=90,
                )
                st.session_state.final_action = r.json().get("action_result", "Remediation executed.")
                st.rerun()
            if b2.button("❌ Reject Action", use_container_width=True):
                r = requests.post(
                    f"{API_URL}/approve",
                    json={"thread_id": data["thread_id"], "decision": "reject"},
                    timeout=90,
                )
                st.session_state.final_action = r.json().get("action_result", "Remediation rejected.")
                st.rerun()

        if st.session_state.final_action:
            st.info(st.session_state.final_action)
