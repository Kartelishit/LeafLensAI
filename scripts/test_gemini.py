import os
from pathlib import Path
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv(Path.home() / "LeafLensAI" / ".env", override=True)

key = os.getenv("GEMINI_API_KEY")
model = os.getenv("GEMINI_MODEL")

if not key:
    raise SystemExit("API key missing from .env")

print("Model:", model)
print("Testing Gemini...")

client = genai.Client(
    api_key=key,
    http_options=types.HttpOptions(
        timeout=60000,
        retry_options=types.HttpRetryOptions(attempts=1)
    )
)

try:
    response = client.models.generate_content(
        model=model,
        contents="Reply exactly: LeafLensAI Gemini connected!",
        config=types.GenerateContentConfig(
            max_output_tokens=128,
            thinking_config=types.ThinkingConfig(
                thinking_level=types.ThinkingLevel.MINIMAL
            )
        )
    )
    print("\nSUCCESS:", response.text)

except Exception as e:
    print("\nERROR:", type(e).__name__)
    print(str(e))

finally:
    client.close()
