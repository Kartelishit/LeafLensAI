import os
from dotenv import load_dotenv
from google import genai

load_dotenv()

key = os.getenv("GEMINI_API_KEY")
model = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

if not key:
    raise RuntimeError("Gemini API key missing.")

client = genai.Client(api_key=key)

response = client.models.generate_content(
    model=model,
    contents="You are LeafLensAI. Reply: Gemini connection successful!"
)

print("\nMODEL:", model)
print("RESPONSE:", response.text)

client.close()
