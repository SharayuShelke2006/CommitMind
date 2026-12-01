
import os
import json

from dotenv import load_dotenv
from openai import (
    APIConnectionError,
    APIError,
    APITimeoutError,
    OpenAI
)

load_dotenv()

AI_PROVIDER = os.getenv("AI_PROVIDER", "openrouter").lower()

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "openrouter/free")
OPENROUTER_TIMEOUT_SECONDS = 60.0


def get_openrouter_client():
    if not OPENROUTER_API_KEY:
        raise ValueError("OPENROUTER_API_KEY missing in .env")

    return OpenAI(
        base_url="https://openrouter.ai/api/v1",
        api_key=OPENROUTER_API_KEY,
        timeout=OPENROUTER_TIMEOUT_SECONDS,
        max_retries=0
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
- Ignore WhatsApp system notifications; they are not commitments.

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

    if AI_PROVIDER != "openrouter":
        raise ValueError(
            f"Unsupported AI provider: {AI_PROVIDER}"
        )

    client = get_openrouter_client()

    try:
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
    except APITimeoutError:
        raise RuntimeError(
            "OpenRouter did not respond within "
            f"{int(OPENROUTER_TIMEOUT_SECONDS)} seconds. "
            "Check your network, API key, and selected model."
        ) from None
    except APIConnectionError:
        raise RuntimeError(
            "Could not connect to OpenRouter. Check your network connection."
        ) from None
    except APIError as error:
        raise RuntimeError(
            "OpenRouter commitment extraction failed "
            f"({type(error).__name__})."
        ) from None

    if not response.choices:
        raise ValueError("OpenRouter returned no response choices.")

    response_text = response.choices[0].message.content
    if not isinstance(response_text, str) or not response_text.strip():
        raise ValueError("OpenRouter returned an empty response.")

    try:
        result = json.loads(response_text)
    except json.JSONDecodeError as error:
        raise ValueError(
            "OpenRouter returned invalid JSON."
        ) from error

    if not isinstance(result, dict):
        raise ValueError("Invalid LLM response: expected a JSON object.")

    commitments = result.get("commitments")
    if not isinstance(commitments, list):
        raise ValueError(
            "Invalid LLM response: 'commitments' must be a list."
        )

    required_fields = {
        "task",
        "person",
        "deadline",
        "status",
        "commitment_type",
        "confidence",
        "evidence",
        "context_required"
    }

    for index, item in enumerate(commitments):
        if not isinstance(item, dict):
            raise ValueError(
                f"Invalid commitment at index {index}: expected an object."
            )

        missing_fields = required_fields - item.keys()
        if missing_fields:
            missing = ", ".join(sorted(missing_fields))
            raise ValueError(
                f"Missing required commitment fields at index {index}: {missing}"
            )

        if not isinstance(item["task"], str) or not item["task"].strip():
            raise ValueError(f"Invalid task at commitment index {index}.")
        if not isinstance(item["person"], str) or not item["person"].strip():
            raise ValueError(f"Invalid person at commitment index {index}.")
        if item["deadline"] is not None and not isinstance(item["deadline"], str):
            raise ValueError(f"Invalid deadline at commitment index {index}.")
        if item["status"] != "pending":
            raise ValueError(
                f"Invalid status at commitment index {index}: expected 'pending'."
            )
        if item["commitment_type"] not in ("definite", "tentative"):
            raise ValueError(
                f"Invalid commitment type at commitment index {index}."
            )
        confidence = item["confidence"]
        if (
            isinstance(confidence, bool)
            or not isinstance(confidence, (int, float))
            or not 0 <= confidence <= 1
        ):
            raise ValueError(
                f"Invalid confidence at commitment index {index}."
            )
        if not isinstance(item["evidence"], str):
            raise ValueError(f"Invalid evidence at commitment index {index}.")
        if not isinstance(item["context_required"], bool):
            raise ValueError(
                f"Invalid context_required at commitment index {index}."
            )

    model = response.model
    if not isinstance(model, str) or not model.strip():
        raise ValueError("OpenRouter response did not include the model name.")

    print("\nExtraction provider: OpenRouter")
    print("Model:", model)

    result["_metadata"] = {
        "provider": "openrouter",
        "model": model
    }
    return result
