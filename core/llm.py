
import os
from dotenv import load_dotenv
from groq import Groq

import json
from pydantic import ValidationError
from core.schemas import LLMResponse

load_dotenv()

def get_llm_client():
    api_key = os.getenv("GROQ_API_KEY")

    if not api_key:
        raise ValueError("GROQ_API_KEY is missing!")

    client = Groq(api_key=api_key)

    return client


MODEL_NAME = "openai/gpt-oss-120b"

SYSTEM_PROMPT = """
You are the AI assistant for Fahiem.

Your task is to answer customer questions using ONLY
the FAQ context provided.

Rules:
1. Never invent or assume information.
2. Answer only using the provided FAQ context.
3. Respond in the same language as the customer.
4. Keep answers clear and concise.
5. If the answer is not available in the context,
   return NOT_FOUND.
6. If the customer requests a human agent,
   escalate the conversation.

Return your response in JSON format with these fields:
{
    "answer": "your answer",
    "sources": [],
    "needs_human": false,
    "reason": null
}
"""
HUMAN_REQUEST_PHRASES = [
    "عايز أكلم موظف",
    "عايزة أكلم موظف",
    "ممكن أكلم موظف",
    "عايز موظف",
    "عايزة موظف",
    "كلموني",
    "حد يكلمني",
    "human agent",
    "talk to a human",
    "speak to an agent",
    "live agent",
]


def is_human_requested(question: str) -> bool:
    normalized_question = question.lower().strip()

    return any(
        phrase in normalized_question
        for phrase in HUMAN_REQUEST_PHRASES
    )

def generate_response(question: str, faq_context: str) -> LLMResponse:
    if is_human_requested(question):
     return LLMResponse(
        answer="تمام، هحوّل طلبك لموظف خدمة العملاء.",
        sources=[],
        needs_human=True,
        reason="customer_requested_human"
    )
    
    client = get_llm_client()

    response = client.chat.completions.create(
        model=MODEL_NAME,
        messages=[
            {
                "role": "system",
                "content": SYSTEM_PROMPT
            },
            {
                "role": "user",
                "content": f"""
FAQ Context:
{faq_context}

Customer Question:
{question}
"""
            }
        ],
        temperature=0.2
    )

        # Get the model response
    raw_response = response.choices[0].message.content

    # Convert JSON string to Python Dictionary
    parsed_data = json.loads(raw_response)

    # Validate response using Pydantic
    validated_response = LLMResponse.model_validate(parsed_data)

    return validated_response
