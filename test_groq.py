
import os
from pathlib import Path
from dotenv import load_dotenv
from groq import Groq

# Load the project's exact .env file
env_path = Path(__file__).resolve().parent / ".env"
load_dotenv(env_path, override=True)

api_key = os.getenv("GROQ_API_KEY")
model = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")

if not api_key:
    print("FAILED: API key not found.")
else:
    try:
        client = Groq(api_key=api_key)

        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "user", "content": "Reply with: Groq connection successful"}
            ],
            max_tokens=50
        )

        print("SUCCESS:", response.choices[0].message.content)

    except Exception as e:
        print("FAILED:", type(e).__name__)
        print("ERROR:", str(e))
