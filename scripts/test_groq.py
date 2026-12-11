"""Check that GROQ_API_KEY works and the model answers.

Run from the repository root:  python scripts/test_groq.py
"""

import os
from dotenv import load_dotenv
from groq import Groq

load_dotenv(override=True)

client = Groq(
    api_key=os.getenv("GROQ_API_KEY")
)

response = client.chat.completions.create(
    model="openai/gpt-oss-120b",
    messages=[
        {
            "role": "user",
            "content": "Say hello and introduce yourself in one sentence."
        }
    ]
)

print(response.choices[0].message.content)
