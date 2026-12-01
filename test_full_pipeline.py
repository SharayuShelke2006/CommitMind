
from backend.pipeline import process_chat

# Sample WhatsApp conversation
chat = """
30/11/26, 10:30 pm - Rahul: I'll send the assignment tomorrow.
30/11/26, 10:32 pm - Sharayu: Okay, please send the PDF too.
30/11/26, 10:35 pm - Rahul: Sure, I'll share both.
"""

records = process_chat(chat, use_ai=True)

print("\nCOMMITMIND MEMORY:\n")
for item in records:
    print("ID:", item[0])
    print("Task:", item[1])
    print("Person:", item[2])
    print("Deadline:", item[3])
    print("Status:", item[4])
    print("Commitment type:", item[5])
    print("Evidence:", item[6])
    print("Confidence:", item[8])
    print("Context required:", bool(item[9]))
    print("Source:", item[10])
    print("Model:", item[11])
    print("-" * 40)
