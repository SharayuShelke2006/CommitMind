
from backend.chat_parser import parse_whatsapp_chat
from backend.extraction import extract_commitments

chat = """
30/11/26, 10:30 pm - Rahul: I'll send the assignment PDF tomorrow.
30/11/26, 10:35 pm - Sharayu: Can you also share the project report?
30/11/26, 10:40 pm - Rahul: Sure, I'll share it by Friday.
30/11/26, 10:45 pm - Sharayu: Maybe I'll review it on Saturday.
"""

messages = parse_whatsapp_chat(chat)

result = extract_commitments(messages)

print("\nCOMMITMIND AI EXTRACTION")
print("=" * 50)
print("Provider:", result["_metadata"]["provider"])
print("Model:", result["_metadata"]["model"])

for item in result["commitments"]:
    print("\nTask:", item["task"])
    print("Person:", item["person"])
    print("Deadline:", item["deadline"])
    print("Status:", item["status"])
    print("Type:", item["commitment_type"])
    print("Confidence:", item["confidence"])
    print("Evidence:", item["evidence"])
    print("Context required:", item["context_required"])
