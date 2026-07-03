import asyncio
from typing import Dict, Any, List
from langgraph.graph import StateGraph, END
from langchain_core.messages import SystemMessage, BaseMessage
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from app.config import settings
from app.logger import logger

from app.agents.state import GraphState, PrivateAgentState
from app.agents.oracle import OracleAgent
from app.agents.angel import AngelAgent
from app.agents.demon import DemonAgent

class MinosChatGraph:
    def __init__(self):
        self.config = settings
            
        self.oracle = OracleAgent()
        self.angel = AngelAgent()
        self.demon = DemonAgent()
        
        self.llm = ChatOpenAI(
            model=self.config.llm.model_name,
            temperature=self.config.llm.temperature
        )
        
        self.workflow = StateGraph(GraphState)
        self._build_graph()

    def _build_graph(self):
        self.workflow.add_node("compact", self.node_compact)
        self.workflow.add_node("evaluate", self.node_evaluate)
        self.workflow.add_node("debate", self.node_debate)
        
        self.workflow.set_entry_point("compact")
        self.workflow.add_edge("compact", "evaluate")
        self.workflow.add_edge("evaluate", "debate")
        self.workflow.add_edge("debate", END)
        
        self.app = self.workflow.compile()

    async def node_compact(self, state: GraphState) -> Dict[str, Any]:
        messages = state.get("messages", [])
        threshold = self.config.compaction.threshold
        keep_recent = self.config.compaction.keep_recent
        
        if len(messages) <= threshold:
            return {}
            
        logger.info(f"Compacting message history (length {len(messages)} > threshold {threshold})")
        messages_to_compact = messages[:-keep_recent]
        recent_messages = messages[-keep_recent:]
        
        prompt = ChatPromptTemplate.from_messages([
            ("system", "Summarize the following debate history between Sunny (Angel), Crowley (Demon), and the User. "
                       "Focus on the main arguments and the user's changing stance. Keep it highly concise."),
            ("placeholder", "{messages}")
        ])
        
        chain = prompt | self.llm
        summary_result = await chain.ainvoke({"messages": messages_to_compact})
        new_summary = summary_result.content
        
        old_summary = state.get("compactor_summary", "")
        combined_summary = f"{old_summary}\n\nPrevious Summary:\n{new_summary}".strip()
        logger.debug(f"History compacted. Summary preview: {new_summary[:100]}...")
        
        compacted_messages = [
            SystemMessage(content=f"Summary of previous discussion:\n{combined_summary}")
        ] + recent_messages
        
        return {
            "messages": compacted_messages,
            "compactor_summary": combined_summary
        }

    async def node_evaluate(self, state: GraphState) -> Dict[str, Any]:
        logger.debug("Entering Oracle evaluation node...")
        return await self.oracle.evaluate(state)

    async def node_debate(self, state: GraphState) -> Dict[str, Any]:
        logger.debug("Entering debate node. Spawning parallel reasoning tasks...")
        status_cb = state.get("status_callback")
        message_cb = state.get("message_callback")
        if status_cb:
            await status_cb("Sunny & Crowley are reasoning...")

        angel_reason_task = asyncio.create_task(self.angel.reason(state))
        demon_reason_task = asyncio.create_task(self.demon.reason(state))
        
        done, pending = await asyncio.wait(
            [angel_reason_task, demon_reason_task],
            return_when=asyncio.FIRST_COMPLETED
        )
        
        finished_task = done.pop()
        first_result = finished_task.result()
        
        # Determine who finished first
        if "angel_state" in first_result:
            first_agent_name = "Sunny (Angel)"
            first_agent = self.angel
            second_agent_name = "Crowley (Demon)"
            second_agent = self.demon
            second_reason_task = demon_reason_task
        else:
            first_agent_name = "Crowley (Demon)"
            first_agent = self.demon
            second_agent_name = "Sunny (Angel)"
            second_agent = self.angel
            second_reason_task = angel_reason_task
            
        logger.info(f"{first_agent_name} finished reasoning first and acquired the lock.")
        if status_cb:
            await status_cb(f"{first_agent_name} is typing...")
            
        # Update state with the first agent's reasoning
        state.update(first_result)
        
        # First agent speaks
        logger.debug(f"Generating public response for {first_agent_name}...")
        first_speak_result = await first_agent.speak(state)
        first_msg = first_speak_result["messages"][0]
        
        # Stream the first message immediately
        if message_cb:
            name = first_agent_name.split(" ")[0]
            await message_cb(name, first_msg.content)
            
        # Append first message to public messages
        state["messages"] = list(state.get("messages", [])) + [first_msg]
        
        # Pause to let user digest the first message
        await asyncio.sleep(1.5)
        
        # Wait for the second agent's reasoning task to finish
        logger.debug(f"Waiting for {second_agent_name} reasoning to complete...")
        second_reason_result = await second_reason_task
        state.update(second_reason_result)
        
        # Second agent does adaptive reasoning on the first agent's message
        logger.info(f"{second_agent_name} running adaptive short reasoning on: '{first_msg.content[:50]}...'")
        if status_cb:
            await status_cb(f"{second_agent_name} is typing...")
            
        second_adaptive_result = await second_agent.reason_adaptive(state, first_msg.content)
        state.update(second_adaptive_result)
        
        # Second agent speaks
        logger.debug(f"Generating public response for {second_agent_name}...")
        second_speak_result = await second_agent.speak(state)
        second_msg = second_speak_result["messages"][0]
        
        # Stream the second message immediately
        if message_cb:
            name = second_agent_name.split(" ")[0]
            await message_cb(name, second_msg.content)
            
        if status_cb:
            await status_cb("")
            
        # Combine messages update
        return {
            "messages": [first_msg, second_msg],
            "angel_state": state.get("angel_state"),
            "demon_state": state.get("demon_state")
        }
        
    async def run(self, messages: List[BaseMessage], active_topic: str, oracle_score: int, angel_state: Dict, demon_state: Dict, status_callback: Any = None, message_callback: Any = None) -> Dict[str, Any]:
        initial_state = {
            "messages": messages,
            "oracle_score": oracle_score,
            "oracle_reasoning": "",
            "active_topic": active_topic,
            "compactor_summary": "",
            "angel_state": angel_state,
            "demon_state": demon_state,
            "status_callback": status_callback,
            "message_callback": message_callback
        }
        return await self.app.ainvoke(initial_state)
