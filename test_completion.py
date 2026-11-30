
from backend.database import init_db, save_commitments, get_all_commitments
from backend.completion_detector import detect_completion

# Initialize database
init_db()

# Insert sample commitment
sample = [
    {
        "task": "Send assignment PDF",
        "person": "Rahul",
        "deadline": "Tomorrow",
        "status": "pending",
        "commitment_type": "definite",
        "evidence": "I'll send the assignment PDF tomorrow."
    }
]

save_commitments(sample)

print("\nBEFORE FOLLOW-UP:")
for item in get_all_commitments():
    print(item)

# Simulate Rahul's follow-up message
followup = "I've sent the assignment PDF."

result = detect_completion(followup, "Rahul")

print("\nCOMPLETION DETECTION RESULT:")
print(result)

print("\nAFTER FOLLOW-UP:")
for item in get_all_commitments():
    print(item)
