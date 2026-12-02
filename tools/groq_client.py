
import os
import time
from pathlib import Path

from dotenv import load_dotenv
from groq import Groq

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = PROJECT_ROOT / ".env"

load_dotenv(ENV_FILE, override=True)

API_KEY = os.getenv("GROQ_API_KEY")
MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")

client = None


def get_client():
    global client

    key = os.getenv("GROQ_API_KEY")

    if not key:
        raise RuntimeError(
            "GROQ_API_KEY missing. Check your project-root .env file."
        )

    if client is None:
        client = Groq(api_key=key)

    return client


def ask_groq(prompt, max_tokens=800, system_message=None):

    messages = []

    if system_message:
        messages.append({
            "role": "system",
            "content": system_message
        })

    messages.append({
        "role": "user",
        "content": str(prompt)
    })

    for attempt in range(4):
        try:
            response = get_client().chat.completions.create(
                model=MODEL,
                messages=messages,
                max_tokens=max_tokens,
                temperature=0.2
            )

            return response.choices[0].message.content or ""

        except Exception as exc:

            if getattr(exc, "status_code", None) == 429 and attempt < 3:
                time.sleep(2 ** (attempt + 1))
                continue

            raise



def chat_with_tools(messages, tools, max_tokens=1200):
    """
    Send a tool-calling request to Groq with a smaller
    output budget to help control token usage.
    """
    return get_client().chat.completions.create(
        model=MODEL,
        messages=messages,
        tools=tools,
        tool_choice="auto",
        max_tokens=max_tokens,
        temperature=0.1
    )
