
import json
from core.llm import generate_response

question = "عايزة أكلم موظف خدمة العملاء"

response = generate_response(question)

print("Fahiem Response:")
print(response.model_dump())

with open("output.txt", "w", encoding="utf-8") as file:
    json.dump(
        response.model_dump(),
        file,
        ensure_ascii=False,
        indent=4
    )

print("\nResponse saved to output.txt")
