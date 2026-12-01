
from backend.chat_parser import parse_whatsapp_chat
from backend.database import (
    init_db,
    save_commitments,
    get_all_commitments
)
from backend.completion_detector import detect_completion
from backend.lifecycle import (
    detect_cancellation,
    detect_deadline_update,
    mark_overdue_commitments
)


def process_chat(chat_text, use_ai=False, return_details=False):

    # Initialize database
    init_db()

    # Step 1: Parse WhatsApp messages
    messages = parse_whatsapp_chat(chat_text)

    print("\nTotal messages:", len(messages))
    extracted_count = 0

    # Step 2: Extract commitments
    if use_ai:
        from backend.extraction import extract_commitments

        result = extract_commitments(messages)
        commitments = result.get("commitments", [])
        extracted_count = len(commitments)

        if commitments:
            metadata = result["_metadata"]
            save_commitments(
                commitments,
                source=metadata["provider"],
                model=metadata["model"]
            )

    # Step 3: Check follow-up messages
    for index, msg in enumerate(messages):
        context = " ".join(
            previous["message"]
            for previous in messages[max(0, index - 2):index]
        )

        result = detect_completion(
            msg["message"],
            msg["sender"],
            context=context
        )

        if result["success"]:
            print(f"\nCommitment {result['commitment_id']} completed.")
            continue

        result = detect_cancellation(
            msg["message"],
            msg["sender"],
            context=context
        )
        if result["success"]:
            print(f"\nCommitment {result['commitment_id']} cancelled.")
            continue

        result = detect_deadline_update(
            msg["message"],
            msg["sender"],
            context=context
        )
        if result["success"]:
            print(f"\nCommitment {result['commitment_id']} deadline updated.")

    mark_overdue_commitments()

    records = get_all_commitments()
    if return_details:
        return {
            "records": records,
            "message_count": len(messages),
            "extracted_count": extracted_count
        }
    return records
