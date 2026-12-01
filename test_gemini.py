
import os
from dotenv import load_dotenv
from google import genai

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")
model = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

if not api_key:
    raise ValueError("Gemini API key missing!")

client = genai.Client(api_key=api_key)

print("Testing Gemini API...")
print("Model:", model)

try:
    response = client.models.generate_content(
        model=model,
        contents="""
        Identify the commitment in this message:
        "I'll submit my machine learning assignment by Friday."

        Return the task, person, and deadline as JSON.
        """
    )

    print("\nGEMINI RESPONSE:")
    print(response.text)

    print("\nGemini API is working!")

except Exception as error:
    print("\nGEMINI API ERROR:")
    print(type(error).__name__)
