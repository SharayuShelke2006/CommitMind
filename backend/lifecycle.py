import re
from datetime import date, datetime, timedelta

from backend.database import (
    get_all_commitments,
    update_deadline,
    update_status
)

_COMPLETION_CANCEL_PATTERNS = [
    r"\b(?:cancel(?:led|ed)?|no longer able|won't be able|will not be able|"
    r"can't do|cannot do|not going to)\b"
]
_DEADLINE_CHANGE_PATTERNS = [
    r"\b(?:instead|reschedul\w*|postpon\w*|move the deadline|"
    r"change the deadline|new deadline|due date is now|push the deadline)\b"
]
_DEADLINE_VALUE = re.compile(
    r"\b(?:to|until|till|by|on|is now|is|now|for)\s+"
    r"(tomorrow|today|tonight|next\s+week|next\s+"
    r"(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)|"
    r"monday|tuesday|wednesday|thursday|friday|saturday|sunday|"
    r"\d{1,2}[/-]\d{1,2}(?:[/-]\d{2,4})?|\d{4}-\d{1,2}-\d{1,2})\b",
    re.IGNORECASE
)
_STOP_WORDS = {
    "a", "an", "and", "by", "do", "done", "for", "from", "have",
    "i", "it", "my", "of", "on", "send", "sent", "the", "this",
    "to", "with", "you", "your"
}
_WORD_FORMS = {
    "called": "call",
    "completed": "complete",
    "delivered": "deliver",
    "finished": "finish",
    "sent": "send",
    "shared": "share",
    "submitted": "submit",
    "uploaded": "upload"
}
_WEEKDAYS = {
    "monday": 0,
    "tuesday": 1,
    "wednesday": 2,
    "thursday": 3,
    "friday": 4,
    "saturday": 5,
    "sunday": 6
}


def _tokens(text):
    words = re.findall(r"[a-z0-9]+", (text or "").lower())
    return {
        _WORD_FORMS.get(word, word)
        for word in words
    }


def task_match_score(message, task, context=""):
    task_words = _tokens(task) - _STOP_WORDS
    if not task_words:
        return 0.0

    evidence_words = _tokens(f"{message} {context}")
    matched = task_words.intersection(evidence_words)
    if not matched:
        return 0.0

    required_matches = 1 if len(task_words) <= 2 else (len(task_words) + 1) // 2
    if len(matched) < required_matches:
        return 0.0
    return len(matched) / len(task_words)


def _matching_commitment(message, sender, context, statuses):
    sender_key = " ".join((sender or "").lower().split())
    matches = []
    for item in get_all_commitments():
        if item[4] not in statuses:
            continue
        if " ".join((item[2] or "").lower().split()) != sender_key:
            continue
        score = task_match_score(message, item[1], context)
        if score:
            matches.append((score, item))

    if not matches:
        return None

    best_score = max(score for score, _ in matches)
    best = [item for score, item in matches if score == best_score]
    return best[0] if len(best) == 1 else None


def detect_cancellation(message, sender, context=""):
    text = (message or "").lower()
    if not any(re.search(pattern, text) for pattern in _COMPLETION_CANCEL_PATTERNS):
        return {"success": False, "message": "No clear cancellation statement found."}

    commitment = _matching_commitment(
        message,
        sender,
        context,
        {"pending", "updated"}
    )
    if commitment is None:
        return {"success": False, "message": "No unambiguous commitment matched."}

    reason = message.strip()
    update_status(commitment[0], "cancelled", reason=reason)
    return {
        "success": True,
        "commitment_id": commitment[0],
        "task": commitment[1],
        "person": commitment[2],
        "new_status": "cancelled",
        "reason": reason
    }


def detect_deadline_update(message, sender, context=""):
    text = message or ""
    lowered = text.lower()
    if not any(
        re.search(pattern, lowered)
        for pattern in _DEADLINE_CHANGE_PATTERNS
    ):
        return {"success": False, "message": "No deadline revision found."}

    value_match = _DEADLINE_VALUE.search(text)
    if value_match is None:
        return {"success": False, "message": "No revised deadline was clear."}

    commitment = _matching_commitment(
        message,
        sender,
        context,
        {"pending", "updated"}
    )
    if commitment is None:
        return {"success": False, "message": "No unambiguous commitment matched."}

    new_deadline = value_match.group(1)
    update_deadline(
        commitment[0],
        new_deadline,
        reason=message.strip()
    )
    return {
        "success": True,
        "commitment_id": commitment[0],
        "task": commitment[1],
        "person": commitment[2],
        "old_deadline": commitment[3],
        "new_deadline": new_deadline
    }


def parse_deadline(value, reference_date=None):
    if not value or not isinstance(value, str):
        return None

    reference = reference_date or date.today()
    if isinstance(reference, datetime):
        reference = reference.date()

    cleaned = value.strip().lower()
    iso_text = cleaned.replace("z", "+00:00")
    try:
        return datetime.fromisoformat(iso_text).date()
    except ValueError:
        pass

    date_formats = (
        "%Y-%m-%d",
        "%d/%m/%Y",
        "%d/%m/%y",
        "%m/%d/%Y",
        "%m/%d/%y",
        "%d-%m-%Y",
        "%d-%m-%y"
    )
    for date_format in date_formats:
        try:
            return datetime.strptime(cleaned, date_format).date()
        except ValueError:
            continue

    if cleaned in {"today", "tonight"}:
        return reference
    if cleaned == "tomorrow":
        return reference + timedelta(days=1)
    if cleaned == "next week":
        return reference + timedelta(days=7)

    next_weekday = cleaned.removeprefix("next ")
    if next_weekday in _WEEKDAYS:
        days_ahead = (_WEEKDAYS[next_weekday] - reference.weekday()) % 7
        if cleaned.startswith("next ") and days_ahead == 0:
            days_ahead = 7
        return reference + timedelta(days=days_ahead)
    return None


def _created_date(value):
    if not value:
        return date.today()
    try:
        return datetime.fromisoformat(str(value)).date()
    except ValueError:
        return date.today()


def mark_overdue_commitments(today=None):
    today = today or date.today()
    changed = []
    for item in get_all_commitments():
        if item[4] not in {"pending", "updated"}:
            continue
        deadline = parse_deadline(item[3], _created_date(item[7]))
        if deadline is not None and deadline < today:
            update_status(
                item[0],
                "overdue",
                reason=f"Deadline passed on {deadline.isoformat()}."
            )
            changed.append(item[0])
    return changed
