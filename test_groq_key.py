
import requests
from pathlib import Path
from dotenv import load_dotenv, dotenv_values

project_dir = Path(__file__).resolve().parent
load_dotenv(project_dir / ".env", override=True)

key = dotenv_values(project_dir / ".env").get("GROQ_API_KEY", "")

response = requests.get(
    "https://api.groq.com/openai/v1/models",
    headers={"Authorization": f"Bearer {key}"},
    timeout=20
)

print("HTTP Status:", response.status_code)

if response.status_code == 200:
    print("SUCCESS: Groq API key is valid.")
    print("Available models:", len(response.json().get("data", [])))
else:
    print("FAILED:", response.text[:500])
