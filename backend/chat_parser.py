
import re


def parse_whatsapp_chat(chat_text):

    messages = []

    pattern = r"^(\d{1,2}/\d{1,2}/\d{2,4}),?\s+(\d{1,2}:\d{2}\s?(?:am|pm|AM|PM))\s+-\s+([^:]+):\s*(.*)$"

    lines = chat_text.splitlines()

    for line in lines:

        match = re.match(pattern, line.strip())

        if match:
            date, time, sender, message = match.groups()

            messages.append({
                "date": date,
                "time": time,
                "sender": sender.strip(),
                "message": message.strip()
            })

    return messages
