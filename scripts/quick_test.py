"""Tiny REPL for asking Fahiem questions from the terminal.

Run from the repository root:  python scripts/quick_test.py
Type `exit` to quit.
"""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from core.llm import answer

while True:
    question = input("\nYou: ")

    if question.lower() == "exit":
        break

    response = answer(question)

    print("\nFahiem:")
    print(response)
