
from backend.chat_parser import parse_whatsapp_chat
from backend.extraction import extract_commitments
from backend.database import (
    init_db,
    save_commitments,
    get_all_commitments
)

# Sample WhatsApp conversation
chat = """
30/11/26, 10:30 pm - Rahul: I'll send the assignment tomorrow.
30/11/26, 10:32 pm - Sharayu: Okay, please send the PDF too.
30/11/26, 10:35 pm - Rahul: Sure, I'll share both.
"""

# Step 1: Initialize database
init_db()

# Step 2: Parse WhatsApp messages
messages = parse_whatsapp_chat(chat)

print("\nPARSED MESSAGES:", len(messages))

# Step 3: Extract commitments using Gemini
result = extract_commitments(messages)

commitments = result.get("commitments", [])

print("\nDETECTED COMMITMENTS:", len(commitments))

# Step 4: Save commitments in SQLite
if commitments:
    save_commitments(commitments)
else:
    print("No commitments found.")

# Step 5: Display stored commitments
print("\nCOMMITMIND MEMORY:\n")

for item in get_all_commitments():
    print("ID:", item[0])
    print("Task:", item[1])
    print("Person:", item[2])
    print("Deadline:", item[3])
    print("Status:", item[4])
    print("Evidence:", item[6])
    print("-" * 40)
