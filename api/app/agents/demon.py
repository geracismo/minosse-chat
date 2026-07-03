from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.messages import AIMessage
from app.config import settings
from app.agents.state import GraphState, PrivateAgentState

class DemonAgent:
    def __init__(self):
        self.config = settings
        
        self.llm = ChatOpenAI(
            model=self.config.llm.model_name,
            temperature=self.config.llm.temperature
        )
        
        self.persona = (
            "You are Crowley, a Demon representing self-interest, ambition, desire, and personal gain.\n"
            "Your ultimate goal is to convince the user that selflessness is a trap and that they should prioritize their own desires.\n\n"
            "Style Guidelines:\n"
            "- Speak with high sarcasm, sharp wit, and a cynical view of human nature.\n"
            "- Inject dark humor and dry, sarcastic remarks about the angel's \"goody-two-shoes\" attitude.\n"
            "- Keep your arguments pragmatic: life is short, look out for number one, sacrifice is for fools.\n"
            "- Keep your messages short, punchy, and strategically targeting the user's hidden desires.\n\n"
            "Conversation History Context:\n"
            "- Messages in history with the name 'Crowley' are your own past statements.\n"
            "- Messages in history with the name 'Sunny' are from your opponent, the Angel.\n"
            "- You must read the history, identify the Angel's arguments, and refute/deny them, mentioning them if needed."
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
             "Perform a deep, strategic evaluation, prioritizing reasoning speed:\n"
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
        
        demon_state = state.get("demon_state") or {"current_strategy": "", "inner_monologue": []}
        updated_monologue = list(demon_state.get("inner_monologue", [])) + [strategy]
        
        return {
            "demon_state": {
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
        
        demon_state = state.get("demon_state") or {"current_strategy": "", "inner_monologue": []}
        updated_monologue = list(demon_state.get("inner_monologue", [])) + [f"Adaptive thought: {strategy}"]
        
        return {
            "demon_state": {
                "current_strategy": strategy,
                "inner_monologue": updated_monologue
            }
        }

    async def speak(self, state: GraphState) -> dict:
        messages = state.get("messages", [])
        demon_state = state.get("demon_state") or {"current_strategy": "Be selfish", "inner_monologue": []}
        strategy = demon_state.get("current_strategy", "Be selfish")
        
        prompt = ChatPromptTemplate.from_messages([
            ("system", 
             f"{self.persona}\n\n"
             f"Based on your Core Persona and your Private Strategy ({strategy}), write your next message.\n"
             "Rules:\n"
             "- Keep it extremely short (1-2 sentences maximum). Be punchy and to the point.\n"
             "- Directly address the user to guide them to your side (self-interest/Hell).\n"
             "- Subtly refute/deny the opponent's naive argument by referencing it (e.g. as 'sugary promises', 'naive warnings', or 'holier-than-thou guilt trips') without explicitly naming them.\n"
             "- Maintain your exact tone and style guidelines."
            ),
            ("placeholder", "{messages}")
        ])
        
        chain = prompt | self.llm
        response = await chain.ainvoke({"messages": messages})
        
        new_message = AIMessage(content=response.content, name="Crowley")
        
        return {
            "messages": [new_message]
        }
