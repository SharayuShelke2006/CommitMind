
from backend.database import (
    init_db,
    save_commitments,
    get_all_commitments,
    update_status
)

# 1. Initialize database
init_db()

# 2. Sample commitment data
sample_data = [
    {
        "task": "Submit assignment",
        "person": "Rahul",
        "deadline": "Tomorrow",
        "status": "pending",
        "commitment_type": "definite",
        "evidence": "I'll submit the assignment tomorrow."
    },
    {
        "task": "Share project documentation",
        "person": "Sharayu",
        "deadline": None,
        "status": "pending",
        "commitment_type": "definite",
        "evidence": "I'll share the documentation."
    }
]

# 3. Save commitments
save_commitments(sample_data)

# 4. Display all commitments
print("\nALL SAVED COMMITMENTS:\n")

for item in get_all_commitments():
    print(item)

# 5. Update first commitment
update_status(1, "completed")

# 6. Display updated records
print("\nAFTER STATUS UPDATE:\n")

for item in get_all_commitments():
    print(item)
