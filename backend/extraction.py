
import os
import json

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

AI_PROVIDER = os.getenv("AI_PROVIDER", "openrouter").lower()

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "openrouter/free")


def get_openrouter_client():
    if not OPENROUTER_API_KEY:
        raise ValueError("OPENROUTER_API_KEY missing in .env")

    return OpenAI(
        base_url="https://openrouter.ai/api/v1",
        api_key=OPENROUTER_API_KEY
    )


def extract_commitments(messages):

    conversation = ""

    for msg in messages:
        conversation += (
            f"Date: {msg['date']} | "
            f"Time: {msg['time']} | "
            f"Sender: {msg['sender']} | "
            f"Message: {msg['message']}\n"
        )

    prompt = """
You are CommitMind, an intelligent commitment extraction system.

Analyze the complete conversation and identify commitments.

A commitment is a clear promise or intention by a person
to perform a specific future action.

For every commitment, extract:

1. task: Clear description of the promised action.
2. person: Person making the commitment.
3. deadline: Mentioned deadline, otherwise null.
4. status: Initially pending.
5. commitment_type: definite or tentative.
6. confidence: Number between 0 and 1.
7. evidence: Original message supporting the commitment.
8. context_required: true if surrounding messages were
   necessary to understand the commitment.

IMPORTANT RULES:

- Understand the conversation, not just individual keywords.
- Consider the speaker of each message.
- "I'll send it" is a commitment if context identifies
  what "it" refers to.
- "Can you send it?" is a request, not a commitment.
- "I won't send it" is not a commitment.
- "Maybe I'll send it" is tentative.
- "I already sent it" is a completed past action,
  not a new future commitment.
- Do not invent tasks, people or deadlines.
- Use null when a deadline cannot be determined.
- Do not extract ordinary suggestions as definite promises.
- Avoid duplicate commitments.

Return ONLY valid JSON in this exact structure:

{
  "commitments": [
    {
      "task": "Submit assignment",
      "person": "Sharayu",
      "deadline": "Friday",
      "status": "pending",
      "commitment_type": "definite",
      "confidence": 0.95,
      "evidence": "I'll submit my assignment by Friday.",
      "context_required": false
    }
  ]
}

If there are no commitments, return:
{"commitments": []}

CONVERSATION:

""" + conversation

    if AI_PROVIDER == "openrouter":

        client = get_openrouter_client()

        response = client.chat.completions.create(
            model=OPENROUTER_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are CommitMind. "
                        "Extract commitments accurately "
                        "and return valid JSON only."
                    )
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            response_format={"type": "json_object"},
            temperature=0
        )

        response_text = response.choices[0].message.content

        if not response_text:
            raise ValueError("LLM returned an empty response.")

        result = json.loads(response_text)

        if not isinstance(result.get("commitments"), list):
            raise ValueError("Invalid LLM response structure.")

        for item in result["commitments"]:
            required_fields = [
                "task",
                "person",
                "deadline",
                "status",
                "commitment_type",
                "confidence",
                "evidence",
                "context_required"
            ]

            for field in required_fields:
                if field not in item:
                    raise ValueError(
                        f"Missing field in LLM response: {field}"
                    )

        print("\nExtraction provider: OpenRouter")
        print("Model:", response.model)

        return result

    else:
        raise ValueError(
            f"Unsupported AI provider: {AI_PROVIDER}"
        )
