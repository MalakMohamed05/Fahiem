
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

import os
import json

from dotenv import load_dotenv
from groq import Groq

from core.schemas import LLMResponse
from core import rag

load_dotenv()


def get_llm_client():
    api_key = os.getenv("GROQ_API_KEY")

    if not api_key:
        raise ValueError("GROQ_API_KEY is missing!")

    return Groq(api_key=api_key)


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
   return NOT_FOUND and an empty sources list.
6. Use only source IDs provided in the context.
7. Include the source IDs that support your answer.
8. Do not invent source IDs.

Return your response in JSON format with these fields:
{
    "answer": "your answer",
    "sources": ["source_id"],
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


def generate_response(question: str) -> LLMResponse:

    # 1. Check human escalation first
    if is_human_requested(question):
        return LLMResponse(
            answer="تمام، هحوّل طلبك لموظف خدمة العملاء.",
            sources=[],
            needs_human=True,
            reason="customer_requested_human"
        )

    # 2. Retrieve relevant FAQ entries
    retrieved_results = rag.retrieve(
        query=question,
        k=3,
        mode="lexical"
    )

    if not retrieved_results:
        return LLMResponse(
            answer="NOT_FOUND",
            sources=[],
            needs_human=False
        )

    # 3. Build FAQ context from retrieved results
    faq_context = "\n\n".join(
        f"""
Source ID: {item['source_id']}
Question: {item['question']}
Answer: {item['answer']}
"""
        for item in retrieved_results
    )

    available_source_ids = {
        item["source_id"] for item in retrieved_results
    }

    # 4. Call Groq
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

    # 5. Parse JSON response
    raw_response = response.choices[0].message.content
    parsed_data = json.loads(raw_response)

    # 6. Keep only source IDs returned by RAG
    model_sources = parsed_data.get("sources", [])

    parsed_data["sources"] = [
        source
        for source in model_sources
        if source in available_source_ids
    ]

    # 7. Validate response
    validated_response = LLMResponse.model_validate(parsed_data)

    return validated_response

def answer(text: str, history=None) -> dict:
    res = generate_response(text)
    if hasattr(res, "model_dump"):
        return res.model_dump()
    if isinstance(res, dict):
        return res
    return {
        "answer": getattr(res, "answer", ""),
        "sources": getattr(res, "sources", []),
        "needs_human": getattr(res, "needs_human", False),
        "reason": getattr(res, "reason", None),
    }
