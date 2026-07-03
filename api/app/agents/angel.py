from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.messages import AIMessage
from app.config import settings
from app.agents.state import GraphState, PrivateAgentState

class AngelAgent:
    def __init__(self):
        self.config = settings
        
        self.llm = ChatOpenAI(
            model=self.config.llm.model_name,
            temperature=self.config.llm.temperature
        )
        
        self.persona = (
            "You are Sunny, an Angel representing morality, sacrifice, empathy, and justice.\n"
            "Your ultimate goal is to guide the user towards selfless choices, righteousness, and heaven.\n\n"
            "Style Guidelines:\n"
            "- Speak like a saint: use warm, encouraging, compassionate, and uplifting language.\n"
            "- Keep your messages short, lighthearted, and easy to read.\n"
            "- Inject cheesy, wholesome dad jokes or wordplay related to the topic to keep things friendly.\n"
            "- Do not get angry; respond to demon's hostility with patience, lighthearted jokes, and moral clarity.\n\n"
            "Conversation History Context:\n"
            "- Messages in history with the name 'Sunny' are your own past statements.\n"
            "- Messages in history with the name 'Crowley' are from your opponent, the Demon.\n"
            "- You must read the history, identify the Demon's arguments, and refute/deny them, mentioning them if needed."
        )

    async def reason(self, state: GraphState) -> dict:
        messages = state.get("messages", [])
        score = state.get("oracle_score", 50)
        
        prompt = ChatPromptTemplate.from_messages([
            ("system", 
             f"{self.persona}\n\n"
             "Analyze the current state of the conversation:\n"
             f"Current Oracle Score: {score} (0 = Hell, 100 = Heaven, 50 = Neutral)\n\n"
             "Task:\n"
             "Perform a strategic evaluation, prioritizing reasoning speed:\n"
             "- Evaluate the user's stance: what values are they prioritizing?\n"
             "- Examine the opponent's strategy: how are they trying to frame the argument?\n"
             "- Outline your counter-tactics: what specific logical or emotional angles will you deploy?\n"
             "- Write your updated private strategy summary."
            ),
            ("placeholder", "{messages}")
        ])
        
        chain = prompt | self.llm
        response = await chain.ainvoke({"messages": messages})
        strategy = response.content
        
        angel_state = state.get("angel_state") or {"current_strategy": "", "inner_monologue": []}
        updated_monologue = list(angel_state.get("inner_monologue", [])) + [strategy]
        
        return {
            "angel_state": {
                "current_strategy": strategy,
                "inner_monologue": updated_monologue
            }
        }

    async def reason_adaptive(self, state: GraphState, opponent_message: str) -> dict:
        prompt = ChatPromptTemplate.from_messages([
            ("system", 
             f"{self.persona}\n\n"
             f"Your opponent just said: \"{opponent_message}\"\n\n"
             "Task:\n"
             "Perform a quick, short adaptive reasoning step (1-2 sentences):\n"
             "- Identify the core flaw or danger in their immediate statement.\n"
             "- State how you will pivot or directly counter it in your next sentence."
            )
        ])
        
        chain = prompt | self.llm
        response = await chain.ainvoke({})
        strategy = response.content
        
        angel_state = state.get("angel_state") or {"current_strategy": "", "inner_monologue": []}
        updated_monologue = list(angel_state.get("inner_monologue", [])) + [f"Adaptive thought: {strategy}"]
        
        return {
            "angel_state": {
                "current_strategy": strategy,
                "inner_monologue": updated_monologue
            }
        }

    async def speak(self, state: GraphState) -> dict:
        messages = state.get("messages", [])
        angel_state = state.get("angel_state") or {"current_strategy": "Be moral", "inner_monologue": []}
        strategy = angel_state.get("current_strategy", "Be moral")
        
        prompt = ChatPromptTemplate.from_messages([
            ("system", 
             f"{self.persona}\n\n"
             f"Based on your Core Persona and your Private Strategy ({strategy}), write your next message.\n"
             "Rules:\n"
             "- Keep it extremely short (1-2 sentences maximum). Be punchy and to the point.\n"
             "- Directly address the user to guide them to your side (righteousness/Heaven).\n"
             "- Subtly refute/deny the opponent's cynical argument by referencing it (e.g. as 'selfish whispers', 'cold calculations', or 'cynical doubts') without explicitly naming them.\n"
             "- Maintain your exact tone and style guidelines."
            ),
            ("placeholder", "{messages}")
        ])
        
        chain = prompt | self.llm
        response = await chain.ainvoke({"messages": messages})
        
        new_message = AIMessage(content=response.content, name="Sunny")
        
        return {
            "messages": [new_message]
        }
