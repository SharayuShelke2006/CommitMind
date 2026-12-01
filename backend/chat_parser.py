import re


_DATE = r"(?:\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{4}-\d{1,2}-\d{1,2})"
_TIME = r"\d{1,2}:\d{2}(?::\d{2})?(?:\s*[ap]m)?"
_HEADER = re.compile(
    rf"^\[?(?P<date>{_DATE}),?\s+(?P<time>{_TIME})\]?\s*"
    rf"(?:-\s*|\s+)(?P<body>.*)$",
    re.IGNORECASE
)


def parse_whatsapp_chat(chat_text):
    messages = []
    current_message = None

    for raw_line in chat_text.splitlines():
        line = raw_line.rstrip()
        match = _HEADER.match(line.strip())

        if match:
            body = match.group("body")
            sender, separator, message = body.partition(":")
            if separator:
                sender = sender.strip() or "System"
                message = message.strip()
            else:
                sender = "System"
                message = body.strip()

            current_message = {
                "date": match.group("date"),
                "time": match.group("time").strip(),
                "sender": sender,
                "message": message
            }
            messages.append(current_message)
            continue

        if current_message is not None and line:
            current_message["message"] += "\n" + line

    return messages
