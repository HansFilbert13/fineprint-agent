from __future__ import annotations

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

from fineprint.contract import Citation, Finding
from fineprint.agent.llm import LLM
from fineprint.agent.researcher import research
from fineprint.agent.review import human_review
from fineprint.agent.skeptic import challenge
from fineprint.agent.state import Claim, Evidence, RunState
from fineprint.agent.writer import write

"""
The LangGraph workflow
Researcher -> Skeptic -> human review -> Writer 
"""

def build_graph(llm: LLM, tools: dict):
    """Connect the steps and return the LangGraph app."""
    graph = StateGraph(RunState)
    graph.add_node("researcher", lambda state: research(state, llm, tools))
    graph.add_node("skeptic", lambda state: challenge(state, llm))
    graph.add_node("human_review", human_review)
    graph.add_node("writer", lambda state: write(state, llm))

    graph.add_edge(START, "researcher")
    graph.add_edge("researcher", "skeptic")
    graph.add_edge("skeptic", "human_review")
    graph.add_edge("human_review", "writer")
    graph.add_edge("writer", END)
    serde = JsonPlusSerializer(allowed_msgpack_modules=[Claim, Evidence, Citation, Finding])
    return graph.compile(checkpointer=InMemorySaver(serde=serde))