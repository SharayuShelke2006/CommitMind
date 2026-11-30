
from backend.chat_parser import parse_whatsapp_chat

chat = """
30/11/26, 10:30 pm - Rahul: I'll send the assignment tomorrow.
30/11/26, 10:32 pm - Sharayu: Okay, please send the PDF too.
30/11/26, 10:35 pm - Rahul: Sure, I'll share both.
"""

result = parse_whatsapp_chat(chat)

print("Total messages:", len(result))

for message in result:
    print(message)
