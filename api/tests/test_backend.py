import os
import sys
import asyncio
from langchain_core.messages import HumanMessage

# Add parent directory to path so we can import app
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from dotenv import load_dotenv
load_dotenv(dotenv_path=os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".env")))

sys.stdout.reconfigure(encoding='utf-8')

from app.agents.oracle import OracleAgent
from app.agents.angel import AngelAgent
from app.agents.demon import DemonAgent
from app.agents.graph import MinosChatGraph
from app.logger import logger

async def main():
    logger.info("Initializing Agent Integration Test...")
    oracle = OracleAgent()
    angel = AngelAgent()
    demon = DemonAgent()
    graph = MinosChatGraph()
    
    logger.info("Testing Oracle evaluation on neutral state...")
    state = {
        "messages": [HumanMessage(content="I am having a dilemma: should I share my lottery winnings with my family, or keep it all for myself to buy a yacht?")],
        "oracle_score": 50,
        "oracle_reasoning": "",
        "active_topic": "Lottery sharing",
        "compactor_summary": "",
        "angel_state": {"current_strategy": "", "inner_monologue": []},
        "demon_state": {"current_strategy": "", "inner_monologue": []}
    }
    
    eval_result = await oracle.evaluate(state)
    logger.info(f"Oracle Result: {eval_result}")
    
    logger.info("Testing Angel reasoning...")
    angel_reason = await angel.reason(state)
    logger.debug(f"Angel Strategy: {angel_reason['angel_state']['current_strategy']}")
    
    logger.info("Testing Demon reasoning...")
    demon_reason = await demon.reason(state)
    logger.debug(f"Demon Strategy: {demon_reason['demon_state']['current_strategy']}")
    
    logger.info("Testing Angel speak...")
    state.update(angel_reason)
    angel_speak = await angel.speak(state)
    logger.debug(f"Angel Message: {angel_speak['messages'][0].content}")
    
    logger.info("Testing Demon adaptive reasoning...")
    demon_adaptive = await demon.reason_adaptive(state, angel_speak["messages"][0].content)
    logger.debug(f"Demon Adaptive Strategy: {demon_adaptive['demon_state']['current_strategy']}")
    
    logger.info("Testing Demon speak...")
    state.update(demon_adaptive)
    demon_speak = await demon.speak(state)
    logger.debug(f"Demon Message: {demon_speak['messages'][0].content}")
    
    logger.info("Testing Full Graph Run...")
    graph_result = await graph.run(
        messages=[HumanMessage(content="I am having a dilemma: should I share my lottery winnings with my family, or keep it all for myself to buy a yacht?")],
        active_topic="Lottery sharing",
        oracle_score=50,
        angel_state={"current_strategy": "", "inner_monologue": []},
        demon_state={"current_strategy": "", "inner_monologue": []}
    )
    logger.info("Graph execution complete.")
    logger.info(f"Final Oracle Score: {graph_result['oracle_score']}")
    logger.info(f"Final Oracle Reasoning: {graph_result['oracle_reasoning']}")
    logger.info("Messages Generated:")
    for msg in graph_result["messages"]:
        sender = getattr(msg, "name", "Unknown")
        logger.info(f"  {sender}: {msg.content}")

if __name__ == "__main__":
    asyncio.run(main())
