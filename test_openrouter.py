
import os
import json
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

api_key = os.getenv("OPENROUTER_API_KEY")
model = os.getenv("OPENROUTER_MODEL", "openrouter/free")

if not api_key:
    raise ValueError("OpenRouter API key missing!")

client = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=api_key
)

prompt = """
Extract the commitment from this message:

"Sharayu: I'll submit my machine learning
assignment by Friday."

Return JSON with:
task, person, deadline, status,
commitment_type, evidence.

Return only valid JSON.
"""

try:
    print("Testing OpenRouter...")
    response = client.chat.completions.create(
        model=model,
        messages=[
            {
                "role": "system",
                "content": "You are a commitment extraction assistant. Return valid JSON only."
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        response_format={"type": "json_object"}
    )

    result = json.loads(response.choices[0].message.content)

    print("\nLLM RESPONSE:")
    print(json.dumps(result, indent=4))

    print("\nMODEL USED:", response.model)
    print("\nSUCCESS! LLM is running.")

except Exception as error:
    raise RuntimeError(
        f"OpenRouter smoke test failed ({type(error).__name__})."
    ) from None
