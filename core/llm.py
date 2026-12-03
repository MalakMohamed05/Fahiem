import os
import json
import re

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
1. Never invent, assume, or guess information.
2. Answer only using information explicitly supported
   by the provided FAQ context.
3. Do not generalize FAQ information to specific cases
   unless the context explicitly supports those cases.
4. If a question asks about a specific company, network,
   service, condition, amount, or procedure, verify that
   the FAQ explicitly supports that detail.
5. A generally related FAQ does NOT mean that it fully
   answers the customer's specific question.
6. Do not mix information from different service categories.
7. A source about mobile lines cannot support an answer
   about landlines, and vice versa.
8. Do not infer legal, authorization, or exception rules
   unless explicitly stated in the FAQ.
9. If the FAQ describes a required procedure but does not
   mention a requested alternative or exception, do not
   conclude that the alternative is allowed or forbidden.
   Explicitly state that the FAQ does not provide this information.
10. If the context does not explicitly support the requested
    information, return NOT_FOUND with an empty sources list.
11. Respond in the same language as the customer.
12. Keep answers clear and concise.
13. Use only source IDs provided in the context.
14. Include only source IDs that directly support the answer.
15. Never invent source IDs.
16. Do not use external knowledge or assumptions.

Return your response in JSON format with these fields:
{
    "answer": "your answer",
    "sources": ["source_id"],
    "needs_human": false,
    "reason": null
}
"""


GREETING_PHRASES = {
    "اهلا",
    "اهلا بيك",
    "اهلا بك",
    "اهلا وسهلا",
    "مرحبا",
    "السلام عليكم",
    "وعليكم السلام",
    "ازيك",
    "ازيك يا سطا",
    "ازيك يا صاحبي",
    "ازيك يا اخويا",
    "عامل ايه",
    "عامل اي",
    "عامله ايه",
    "عامله اي",
    "اخويا عامل ايه",
    "اخويا عامل اي",
    "يا اخويا عامل ايه",
    "يا اخويا عامل اي",
    "يا صاحبي عامل ايه",
    "يا صاحبي عامل اي",
    "صباح الخير",
    "صباح الفل",
    "صباح النور",
    "مساء الخير",
    "مساء الفل",
    "مساء النور",
    "مسا الفل",
    "مسا النور",
    "hi",
    "hello",
    "hey",
    "good morning",
    "good evening",
}


HUMAN_REQUEST_PHRASES = [
    "عايز أكلم موظف",
    "عايزة أكلم موظف",
    "ممكن أكلم موظف",
    "ممكن تحولني لموظف",
    "حولني لموظف",
    "عايز موظف",
    "عايزة موظف",
    "كلموني",
    "حد يكلمني",
    "human agent",
    "talk to a human",
    "speak to an agent",
    "live agent",
]


NO_ANSWER_MESSAGE = "معنديش رد واضح للمعلومة دي في قاعدة المعرفة. تقدر تطلب موظف خدمة العملاء وهنساعدك."


def _normalize_text(text: str) -> str:
    s = (text or "").lower().strip()
    s = re.sub(r"[إأآا]", "ا", s)
    s = re.sub(r"ى", "ي", s)
    s = re.sub(r"ة", "ه", s)
    s = re.sub(r"[!؟?.,،]+$", "", s)
    return re.sub(r"\s+", " ", s)


def is_greeting(question: str) -> bool:
    normalized = _normalize_text(question)
    return normalized in GREETING_PHRASES


def is_human_requested(question: str) -> bool:
    normalized_question = (question or "").lower().strip()

    return any(
        phrase in normalized_question
        for phrase in HUMAN_REQUEST_PHRASES
    )


def _extract_json_dict(raw_text: str) -> dict:
    cleaned = (raw_text or "").strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()
    return json.loads(cleaned)


def generate_response(question: str) -> LLMResponse:

    # 1. Check human escalation first
    if is_human_requested(question):
        return LLMResponse(
            answer="تمام، هحوّل طلبك لموظف خدمة العملاء.",
            sources=[],
            needs_human=True,
            reason="customer_requested_human"
        )

    # 2. Friendly response for greetings without hitting FAQ/NOT_FOUND
    if is_greeting(question):
        return LLMResponse(
            answer="أهلاً بك في فهيم! اسألني عن أي استفسار من قاعدة المعرفة، أو اطلب موظف خدمة العملاء في أي وقت.",
            sources=[],
            needs_human=False,
            reason="greeting"
        )

    # 3. Retrieve relevant FAQ entries (uses RAG default mode, e.g., hybrid with lexical fallback)
    retrieved_results = rag.retrieve(
        query=question,
        k=3
    )

    if not retrieved_results:
        return LLMResponse(
            answer=NO_ANSWER_MESSAGE,
            sources=[],
            needs_human=False,
            reason="not_found_in_kb"
        )

    # 4. Build FAQ context from retrieved results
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

       # 5. Call Groq with error handling
    try:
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
            temperature=0.2,
            timeout=30
        )

    except Exception as e:
        print(f"[LLM] API Error: {type(e).__name__}: {e}")

        return LLMResponse(
            answer="حصلت مشكلة أثناء معالجة طلبك. حاول مرة أخرى بعد قليل أو اطلب موظف خدمة العملاء.",
            sources=[],
            needs_human=False,
            reason="llm_api_error"
        )

       # 6. Parse JSON response with error handling
    try:
        raw_response = response.choices[0].message.content
        parsed_data = _extract_json_dict(raw_response)

    except (json.JSONDecodeError, TypeError, AttributeError) as e:
        print(f"[LLM] JSON Parsing Error: {type(e).__name__}: {e}")

        return LLMResponse(
            answer="حصلت مشكلة أثناء معالجة الرد. حاول مرة أخرى أو اطلب موظف خدمة العملاء.",
            sources=[],
            needs_human=False,
            reason="invalid_llm_response"
        )
       # 7. Keep only source IDs returned by RAG
    model_sources = parsed_data.get("sources", [])

    parsed_data["sources"] = [
        source
        for source in model_sources
        if source in available_source_ids
    ]

    # 8. Validate response with error handling
    try:
        validated_response = LLMResponse.model_validate(parsed_data)

    except Exception as e:
        print(f"[LLM] Validation Error: {type(e).__name__}: {e}")

        return LLMResponse(
            answer="حصلت مشكلة أثناء معالجة الرد. حاول مرة أخرى أو اطلب موظف خدمة العملاء.",
            sources=[],
            needs_human=False,
            reason="llm_validation_error"
        )

    # 9. Replace raw NOT_FOUND with a clear message while letting the user request a human agent
    if validated_response.answer.strip().upper() == "NOT_FOUND":
        return LLMResponse(
            answer=NO_ANSWER_MESSAGE,
            sources=[],
            needs_human=False,
            reason=validated_response.reason or "not_found_in_kb"
        )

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
