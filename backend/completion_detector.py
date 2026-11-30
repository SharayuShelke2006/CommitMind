
from backend.database import get_all_commitments, update_status


# Keywords indicating task completion
COMPLETION_KEYWORDS = [
    "done",
    "completed",
    "finished",
    "sent",
    "submitted",
    "shared",
    "uploaded",
    "delivered",
    "finished it",
    "i have done",
    "i've done",
    "i have sent",
    "i've sent",
    "i have submitted",
    "i've submitted"
]


def detect_completion(message, sender):

    message_lower = message.lower()

    # Get all pending commitments
    commitments = get_all_commitments()

    for item in commitments:

        commitment_id = item[0]
        task = item[1].lower()
        person = item[2]
        status = item[4]

        # Only check pending commitments
        if status != "pending":
            continue

        # Only match the person who made the commitment
        if person.lower() != sender.lower():
            continue

        # Check completion keywords
        has_completion_keyword = any(
            keyword in message_lower
            for keyword in COMPLETION_KEYWORDS
        )

        if not has_completion_keyword:
            continue

        # Match task-related words
        task_words = [
            word for word in task.split()
            if len(word) > 3
        ]

        task_matched = any(
            word in message_lower
            for word in task_words
        )

        if task_matched:
            update_status(commitment_id, "completed")

            return {
                "success": True,
                "commitment_id": commitment_id,
                "task": task,
                "person": person,
                "new_status": "completed"
            }

    return {
        "success": False,
        "message": "No matching completed commitment found."
    }
