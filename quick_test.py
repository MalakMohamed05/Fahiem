
from core.llm import answer

while True:
    question = input("\nYou: ")

    if question.lower() == "exit":
        break

    response = answer(question)

    print("\nFahiem:")
    print(response)
