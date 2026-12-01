import re

from backend.database import get_all_commitments, update_status
from backend.lifecycle import task_match_score

COMPLETION_PATTERNS = [
    r"\b(?:i\s+)?(?:have|has|'ve|'s|did)\s+(?:already\s+)?"
    r"(?:sent|submitted|completed|finished|shared|uploaded|delivered|done)\b",
    r"\bdone(?:\s+with\b|[.!?]?$)",
    r"\b(?:task|work|it)\s+is\s+(?:now\s+)?complete\b"
]

NEGATION_PATTERNS = [
    r"\bnot\s+(?:yet|done|completed|finished|sent|submitted)\b",
    r"\b(?:haven't|have not|hasn't|has not|didn't|did not)\s+"
    r"(?:already\s+)?(?:send|submit|complete|finish|share|upload|deliver|do)",
    r"\b(?:won't|will not|can't|cannot)\s+(?:send|submit|complete|finish|share|upload|deliver|do)\b"
]
REQUEST_PATTERNS = [
    r"\b(?:can|could|would) you\b",
    r"\bplease\s+(?:mark|confirm|say)\b"
]


def normalize_text(text):
    text = (text or "").lower()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def contains_completion(message):
    message = (message or "").lower()
    if any(
        re.search(pattern, message)
        for pattern in NEGATION_PATTERNS + REQUEST_PATTERNS
    ):
        return False
    return any(
        re.search(pattern, message)
        for pattern in COMPLETION_PATTERNS
    )


def detect_completion(message, sender, context=""):
    if not contains_completion(message):
        return {
            "success": False,
            "message": "No clear completion statement found."
        }

    sender_key = normalize_text(sender)
    matches = []
    for item in get_all_commitments():
        if item[4] not in {"pending", "updated"}:
            continue
        if normalize_text(item[2]) != sender_key:
            continue

        score = task_match_score(message, item[1], context)
        if score:
            matches.append((score, item))

    if not matches:
        return {
            "success": False,
            "message": "No matching pending commitment found."
        }

    best_score = max(score for score, _ in matches)
    best_matches = [
        item for score, item in matches
        if score == best_score
    ]
    if len(best_matches) != 1:
        return {
            "success": False,
            "message": "Completion evidence matches multiple commitments."
        }

    commitment = best_matches[0]
    update_status(
        commitment[0],
        "completed",
        reason=message.strip()
    )
    return {
        "success": True,
        "commitment_id": commitment[0],
        "task": commitment[1],
        "person": commitment[2],
        "new_status": "completed"
    }
