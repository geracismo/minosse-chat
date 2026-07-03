import os
import json
import asyncio
from typing import Dict, Any, List
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from langchain_core.messages import HumanMessage, AIMessage
from langchain_openai import ChatOpenAI
from dotenv import load_dotenv
from app.config import settings

load_dotenv()

from app.agents.graph import MinosChatGraph
from app.logger import logger

app = FastAPI(title="Minos Chat API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class ChatSession:
    def __init__(self, websocket: WebSocket):
        self.websocket = websocket
        self.graph = MinosChatGraph()
        self.messages: List[Any] = []
        self.oracle_score = 50
        self.active_topic = ""
        
        self.angel_state = {"current_strategy": "", "inner_monologue": []}
        self.demon_state = {"current_strategy": "", "inner_monologue": []}
        
        self.active_task: asyncio.Task = None

    async def send_json(self, data: dict):
        await self.websocket.send_json(data)

    def cancel_active_task(self):
        if self.active_task and not self.active_task.done():
            self.active_task.cancel()

    async def start_game(self, dilemma: str):
        self.cancel_active_task()
        self.active_topic = dilemma
        self.messages = [HumanMessage(content=f"Dilemma: {dilemma}")]
        logger.info(f"Session started with dilemma: {dilemma}")
        
        await self.send_json({
            "type": "status",
            "message": "Game started with dilemma: " + dilemma
        })
        
        self.active_task = asyncio.create_task(self._run_debate_cycle())

    async def receive_user_message(self, content: str):
        self.cancel_active_task()
        self.messages.append(HumanMessage(content=content))
        logger.info(f"User message received: {content}")
        self.active_task = asyncio.create_task(self._run_debate_cycle())

    async def _run_debate_cycle(self):
        try:
            logger.debug("Starting debate cycle in LangGraph orchestrator...")
            async def send_status(msg: str):
                await self.send_json({"type": "status", "message": msg})

            async def send_message(sender: str, content: str):
                await self.send_json({
                    "type": "message",
                    "sender": sender,
                    "content": content
                })

            result = await self.graph.run(
                messages=self.messages,
                active_topic=self.active_topic,
                oracle_score=self.oracle_score,
                angel_state=self.angel_state,
                demon_state=self.demon_state,
                status_callback=send_status,
                message_callback=send_message
            )
            
            # Update internal session state
            self.oracle_score = result.get("oracle_score", self.oracle_score)
            self.angel_state = result.get("angel_state", self.angel_state)
            self.demon_state = result.get("demon_state", self.demon_state)
            
            logger.info(f"Oracle score evaluated: {self.oracle_score} (Reasoning: {result.get('oracle_reasoning')})")
            
            # Send Oracle update
            await self.send_json({
                "type": "oracle",
                "score": self.oracle_score,
                "reasoning": result.get("oracle_reasoning", "")
            })
            
            # Append new messages to the backend's session history (already sent via send_message callback)
            new_msgs = result.get("messages", [])
            for msg in new_msgs:
                self.messages.append(msg)
                logger.info(f"Agent {getattr(msg, 'name', 'Agent')} message recorded in history.")
                
        except asyncio.CancelledError:
            logger.warning("Active debate cycle task was cancelled (User started typing).")
            await self.send_json({
                "type": "status",
                "message": "Agents stopped generating because you started typing."
            })
        except Exception as e:
            logger.error(f"Error in debate cycle: {str(e)}", exc_info=True)
            await self.send_json({
                "type": "error",
                "message": str(e)
            })


@app.get("/api/dilemma/generate")
async def generate_dilemma():
    llm = ChatOpenAI(
        model=settings.llm.model_name,
        temperature=settings.llm.temperature
    )
    
    prompt = (
        "Generate a random, engaging, and brief moral or personal dilemma (1-2 sentences). "
        "The dilemma must put the user in a difficult choice between self-interest/desire and morality/sacrifice. "
        "Do not include options, just state the situation."
    )
    logger.debug("Requesting auto-generated dilemma from LLM...")
    response = await llm.ainvoke(prompt)
    dilemma_text = response.content.strip()
    logger.info(f"Auto-generated dilemma: {dilemma_text}")
    return {"dilemma": dilemma_text}


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    logger.info("WebSocket connection accepted.")
    session = ChatSession(websocket)
    
    try:
        while True:
            data = await websocket.receive_text()
            event = json.loads(data)
            
            event_type = event.get("type")
            
            if event_type == "start":
                dilemma = event.get("topic", "")
                await session.start_game(dilemma)
                
            elif event_type == "message":
                content = event.get("content", "")
                await session.receive_user_message(content)
                
            elif event_type == "typing":
                is_typing = event.get("is_typing", False)
                if is_typing:
                    logger.debug("User is typing; interrupting agent tasks.")
                    session.cancel_active_task()
                    await websocket.send_json({
                        "type": "status",
                        "message": "Typing... Agent generation paused."
                    })
                    
    except WebSocketDisconnect:
        logger.info("WebSocket disconnected.")
        session.cancel_active_task()
