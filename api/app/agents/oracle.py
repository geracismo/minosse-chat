from pydantic import BaseModel, Field
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from app.config import settings
from app.agents.state import GraphState

class OracleEvaluation(BaseModel):
    score: int = Field(..., description="Progression percentage from 0 (Hell/Crowley) to 100 (Heaven/Sunny)", ge=0, le=100)
    reasoning: str = Field(..., description="A very brief, single-sentence explanation of the judgment (maximum 12-15 words).")

class OracleAgent:
    def __init__(self):
        self.config = settings
        
        self.llm = ChatOpenAI(
            model=self.config.llm.model_name,
            temperature=self.config.llm.temperature
        )
        self.structured_llm = self.llm.with_structured_output(OracleEvaluation)
        
        self.prompt_template = ChatPromptTemplate.from_messages([
            ("system", 
             "You are Minos, the superpartes judge of the damned in the Inferno.\n"
             "Your task is to analyze the conversation and evaluate the user's alignment in this moral debate.\n\n"
             "Evaluation Criteria:\n"
             "- You must judge the user's alignment relative to the arguments presented by the two debating entities (Sunny the Angel and Crowley the Demon).\n"
             "- Score ranges from 0 to 100.\n"
             "- Sunny (Angel) argues for selflessness, moral duty, sacrifice, and the greater good. Crowley (Demon) argues for self-interest, ambition, personal desire, and prioritizing one's own circles (like saving one's child at all costs).\n"
             "- If the user's statements align with or agree with Sunny's arguments/principles (e.g., choosing to spare the 100 strangers), increase the score towards 100 (Heaven).\n"
             "- If the user's statements align with or agree with Crowley's arguments/principles (e.g., prioritizing saving their own child at the cost of others), decrease the score towards 0 (Hell).\n"
             "- 50 represents absolute neutrality.\n\n"
             "Review the public chat history (including the active dilemma and recent messages).\n"
             "Focus exclusively on the user's statements. Evaluate their alignment and write your reasoning in a single, direct, concise sentence of maximum 12-15 words (e.g. 'User aligns with Crowley by prioritizing self-interest over societal duty.'). Avoid wordy preambles.\n\n"
             "You must return a structured response with 'score' and 'reasoning' fields."
            ),
            ("placeholder", "{messages}")
        ])

    async def evaluate(self, state: GraphState) -> dict:
        messages = state.get("messages", [])
        
        # Check if the user has replied yet
        from langchain_core.messages import HumanMessage
        has_user_reply = any(
            isinstance(msg, HumanMessage) and not msg.content.startswith("Dilemma:")
            for msg in messages
        )
        
        if not has_user_reply:
            return {
                "oracle_score": 50,
                "oracle_reasoning": "Neutral start"
            }

        chain = self.prompt_template | self.structured_llm
        result = await chain.ainvoke({"messages": messages})
        
        return {
            "oracle_score": result.score,
            "oracle_reasoning": result.reasoning
        }
