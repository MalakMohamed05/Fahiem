import json
from core.llm import generate_response

faq_context = """
السؤال 1:
س: مواعيد الشغل عندكم إيه؟
ج: مواعيد العمل من الساعة 9 الصبح لحد 5 المغرب،
من الأحد للخميس.

السؤال 2:
س: لو عندي مشكلة أكلم الدعم إزاي؟
ج: تقدر تتواصل مع فريق الدعم عن طريق الإيميل:
support@example.com

السؤال 3:
س: ينفع أقدم شكوى؟
ج: أيوه، تقدر تقدم شكوى عن طريق التواصل مع فريق الدعم
وشرح المشكلة بالتفصيل.
"""

question ="لو عندي مشكلة اكلم الدعم ازاي؟"
response = generate_response(
    question=question,
    faq_context=faq_context
)

print("Fahiem Response:")
print(response.model_dump())

# Save response as JSON
with open("output.txt", "w", encoding="utf-8") as file:
    json.dump(
        response.model_dump(),
        file,
        ensure_ascii=False,
        indent=4
    )

print("\nResponse saved to output.txt")