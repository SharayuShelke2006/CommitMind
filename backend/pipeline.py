
from backend.chat_parser import parse_whatsapp_chat
from backend.database import (
    init_db,
    save_commitments,
    get_all_commitments
)
from backend.completion_detector import detect_completion


def process_chat(chat_text, use_ai=False):

    # Initialize database
    init_db()

    # Step 1: Parse WhatsApp messages
    messages = parse_whatsapp_chat(chat_text)

    print("\nTotal messages:", len(messages))

    # Step 2: Extract commitments
    if use_ai:
        from backend.extraction import extract_commitments

        result = extract_commitments(messages)
        commitments = result.get("commitments", [])

        if commitments:
            save_commitments(commitments)

    # Step 3: Check follow-up messages
    for msg in messages:

        result = detect_completion(
            msg["message"],
            msg["sender"]
        )

        if result["success"]:
            print("\nCOMMITMENT COMPLETED!")
            print(result)

    return get_all_commitments()
