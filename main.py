
from backend.pipeline import process_chat
from backend.database import save_commitments

chat = """
30/11/26, 10:30 pm - Rahul: I'll send the assignment PDF tomorrow.
30/11/26, 10:35 pm - Rahul: I've sent the assignment PDF.
30/11/26, 10:40 pm - Sharayu: I'll share the project documentation.
"""

# Temporary sample commitment
sample_commitments = [
    {
        "task": "Send assignment PDF",
        "person": "Rahul",
        "deadline": "Tomorrow",
        "status": "pending",
        "commitment_type": "definite",
        "evidence": "I'll send the assignment PDF tomorrow."
    },
    {
        "task": "Share project documentation",
        "person": "Sharayu",
        "deadline": None,
        "status": "pending",
        "commitment_type": "definite",
        "evidence": "I'll share the project documentation."
    }
]

# Save sample commitments
from backend.database import init_db

init_db()
save_commitments(sample_commitments)

# Process conversation
records = process_chat(chat, use_ai=False)

print("\nFINAL COMMITMIND MEMORY\n")

for item in records:
    print({
        "id": item[0],
        "task": item[1],
        "person": item[2],
        "deadline": item[3],
        "status": item[4]
    })
