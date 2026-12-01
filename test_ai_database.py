
from backend.chat_parser import parse_whatsapp_chat
from backend.extraction import extract_commitments
from backend.database import (
    init_db,
    save_commitments,
    get_all_commitments
)

chat = """
30/11/26, 10:30 pm - Rahul: I'll send the assignment PDF tomorrow.
30/11/26, 10:35 pm - Sharayu: Can you also share the project report?
30/11/26, 10:40 pm - Rahul: Sure, I'll share it by Friday.
30/11/26, 10:45 pm - Sharayu: Maybe I'll review it on Saturday.
"""

init_db()

messages = parse_whatsapp_chat(chat)

result = extract_commitments(messages)

commitments = result["commitments"]
metadata = result["_metadata"]

print("\nACTUAL LLM EXTRACTION")
print("Provider:", metadata["provider"])
print("Model returned by OpenRouter:", metadata["model"])

save_commitments(
    commitments,
    source=metadata["provider"],
    model=metadata["model"]
)

print("\nCOMMITMIND PERMANENT MEMORY")
print("=" * 50)

records = get_all_commitments()

for item in records:
    print({
        "id": item[0],
        "task": item[1],
        "person": item[2],
        "deadline": item[3],
        "status": item[4],
        "commitment_type": item[5],
        "confidence": item[8],
        "context_required": bool(item[9]),
        "source": item[10],
        "model": item[11]
    })
