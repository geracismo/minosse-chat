from typing import TypedDict, List, Callable, Any
from langchain_core.messages import BaseMessage

class PrivateAgentState(TypedDict):
    current_strategy: str
    inner_monologue: List[str]

class GraphState(TypedDict):
    messages: List[BaseMessage]
    oracle_score: int
    oracle_reasoning: str
    active_topic: str
    compactor_summary: str
    status_callback: Callable[[str], Any]
    message_callback: Callable[[str, str], Any]
    
    angel_state: PrivateAgentState
    demon_state: PrivateAgentState

