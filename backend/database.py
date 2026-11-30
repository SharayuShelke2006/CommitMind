
import sqlite3

DB_NAME = "commitmind.db"


def get_connection():
    return sqlite3.connect(DB_NAME)


def init_db():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS commitments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task TEXT NOT NULL,
            person TEXT NOT NULL,
            deadline TEXT,
            status TEXT DEFAULT 'pending',
            commitment_type TEXT,
            evidence TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Preserve completed status when duplicate records exist
    cursor.execute("""
        UPDATE commitments AS c
        SET status = 'completed'
        WHERE EXISTS (
            SELECT 1
            FROM commitments AS d
            WHERE LOWER(TRIM(d.task)) = LOWER(TRIM(c.task))
            AND LOWER(TRIM(d.person)) = LOWER(TRIM(c.person))
            AND LOWER(TRIM(COALESCE(d.evidence, ''))) =
                LOWER(TRIM(COALESCE(c.evidence, '')))
            AND d.status = 'completed'
        )
    """)

    # Remove duplicate records, keeping the oldest ID
    cursor.execute("""
        DELETE FROM commitments
        WHERE id NOT IN (
            SELECT MIN(id)
            FROM commitments
            GROUP BY
                LOWER(TRIM(task)),
                LOWER(TRIM(person)),
                LOWER(TRIM(COALESCE(evidence, '')))
        )
    """)

    conn.commit()
    conn.close()

    print("Database initialized successfully!")


def save_commitments(commitments):
    conn = get_connection()
    cursor = conn.cursor()

    for item in commitments:

        # Check whether this commitment already exists
        cursor.execute("""
            SELECT id FROM commitments
            WHERE LOWER(TRIM(task)) = LOWER(TRIM(?))
            AND LOWER(TRIM(person)) = LOWER(TRIM(?))
            AND LOWER(TRIM(COALESCE(evidence, ''))) =
                LOWER(TRIM(COALESCE(?, '')))
        """, (
            item.get("task"),
            item.get("person"),
            item.get("evidence")
        ))

        existing = cursor.fetchone()

        if existing:
            print("Duplicate skipped:", item.get("task"))
            continue

        cursor.execute("""
            INSERT INTO commitments
            (task, person, deadline, status, commitment_type, evidence)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            item.get("task"),
            item.get("person"),
            item.get("deadline"),
            item.get("status", "pending"),
            item.get("commitment_type"),
            item.get("evidence")
        ))

    conn.commit()
    conn.close()

    print("Commitments saved successfully!")


def get_all_commitments():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT * FROM commitments
        ORDER BY id DESC
    """)

    rows = cursor.fetchall()
    conn.close()

    return rows


def update_status(commitment_id, new_status):
    if new_status not in ["pending", "completed"]:
        raise ValueError("Invalid status!")

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        UPDATE commitments
        SET status = ?
        WHERE id = ?
    """, (new_status, commitment_id))

    conn.commit()
    conn.close()

    print("Commitment status updated!")
