from typing import TypedDict, Annotated, Optional
from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain_core.messages import AnyMessage, SystemMessage
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode
from langgraph.checkpoint.memory import MemorySaver

from backend.tools import TOOLS
from backend.schemas import RCAReport

load_dotenv()


class AgentState(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]
    rca_report: Optional[dict]
    human_decision: Optional[str]
    action_result: Optional[str]


llm = ChatGroq(model="openai/gpt-oss-20b", temperature=0, max_tokens=512, max_retries=3)

llm_with_tools = llm.bind_tools(TOOLS)
structured_llm = llm.with_structured_output(RCAReport)


def investigate_node(state: AgentState):
    response = llm_with_tools.invoke(state["messages"])
    return {"messages": [response]}


def should_continue_tools(state: AgentState):
    last_msg = state["messages"][-1]
    if getattr(last_msg, "tool_calls", None):
        return "tools"
    return "synthesize_rca"


def synthesize_rca_node(state: AgentState):
    prompt = state["messages"] + [
        SystemMessage(
            content=(
                "Produce a concise RCAReport JSON (keep root_cause and recommended_action under 25 words each). "
                "Classify severity strictly: "
                "P1 = complete service outage, CrashLoopBackOff, checkout/auth failure, or data/TLS block; "
                "P2 = degraded latency with fallback, consumer lag, or isolated non-critical error."
            )
        )
    ]
    report: RCAReport = structured_llm.invoke(prompt)
    return {"rca_report": report.model_dump()}


def remediate_node(state: AgentState):
    decision = state.get("human_decision", "reject")
    rca = state.get("rca_report") or {}
    if decision == "approve":
        result = f"EXECUTED: {rca.get('recommended_action', 'Remediation applied')} on {rca.get('service', 'service')}."
    else:
        result = "ABORTED: Human operator rejected automated remediation. Incident escalated for manual review."
    return {"action_result": result}


workflow = StateGraph(AgentState)
workflow.add_node("investigate", investigate_node)
workflow.add_node("tools", ToolNode(TOOLS))
workflow.add_node("synthesize_rca", synthesize_rca_node)
workflow.add_node("remediate", remediate_node)

workflow.set_entry_point("investigate")
workflow.add_conditional_edges(
    "investigate",
    should_continue_tools,
    {"tools": "tools", "synthesize_rca": "synthesize_rca"},
)
workflow.add_edge("tools", "investigate")
workflow.add_edge("synthesize_rca", "remediate")
workflow.add_edge("remediate", END)

memory = MemorySaver()
triage_agent = workflow.compile(checkpointer=memory, interrupt_before=["remediate"])
