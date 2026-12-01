import os
import re
import sqlite3
from difflib import SequenceMatcher
from typing import Any

DB_NAME = os.getenv("COMMITMIND_DB_PATH", "commitmind.db")
COMMITMENT_COLUMNS = (
    "id",
    "task",
    "person",
    "deadline",
    "status",
    "commitment_type",
    "evidence",
    "created_at",
    "confidence",
    "context_required",
    "source",
    "model",
    "updated_at",
    "is_pinned"
)
VALID_STATUSES = {
    "pending",
    "completed",
    "overdue",
    "cancelled",
    "updated"
}


def get_connection():
    conn = sqlite3.connect(DB_NAME, timeout=30)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_connection()
    cursor = conn.cursor()

    try:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS commitments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task TEXT NOT NULL,
                person TEXT NOT NULL,
                deadline TEXT,
                status TEXT DEFAULT 'pending',
                commitment_type TEXT,
                evidence TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                confidence REAL DEFAULT 0.0,
                context_required INTEGER DEFAULT 0,
                source TEXT DEFAULT 'manual',
                model TEXT,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                is_pinned INTEGER DEFAULT 0
            )
        """)

        cursor.execute("PRAGMA table_info(commitments)")
        columns = {column[1] for column in cursor.fetchall()}
        migrations = {
            "confidence": "ALTER TABLE commitments ADD COLUMN confidence REAL DEFAULT 0.0",
            "context_required": "ALTER TABLE commitments ADD COLUMN context_required INTEGER DEFAULT 0",
            "source": "ALTER TABLE commitments ADD COLUMN source TEXT DEFAULT 'manual'",
            "model": "ALTER TABLE commitments ADD COLUMN model TEXT",
            "updated_at": "ALTER TABLE commitments ADD COLUMN updated_at TIMESTAMP",
            "is_pinned": "ALTER TABLE commitments ADD COLUMN is_pinned INTEGER DEFAULT 0"
        }

        for column, sql in migrations.items():
            if column not in columns:
                cursor.execute(sql)

        cursor.execute("""
            UPDATE commitments
            SET updated_at = COALESCE(updated_at, created_at, CURRENT_TIMESTAMP)
            WHERE updated_at IS NULL
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS commitment_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                commitment_id INTEGER NOT NULL,
                old_status TEXT,
                new_status TEXT,
                old_deadline TEXT,
                new_deadline TEXT,
                reason TEXT,
                changed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (commitment_id)
                    REFERENCES commitments(id) ON DELETE CASCADE
            )
        """)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    print("Database initialized successfully!")


def _record_history(
    cursor,
    commitment_id,
    old_status=None,
    new_status=None,
    old_deadline=None,
    new_deadline=None,
    reason=None
):
    cursor.execute("""
        INSERT INTO commitment_history (
            commitment_id, old_status, new_status,
            old_deadline, new_deadline, reason
        )
        VALUES (?, ?, ?, ?, ?, ?)
    """, (
        commitment_id,
        old_status,
        new_status,
        old_deadline,
        new_deadline,
        reason
    ))


def _normalized_words(value):
    stop_words = {"a", "an", "and", "for", "in", "of", "the", "to", "with"}
    return set(re.findall(r"[a-z0-9]+", (value or "").lower())) - stop_words


def _find_duplicate(cursor, task, person, evidence):
    cursor.execute("""
        SELECT id FROM commitments
        WHERE LOWER(TRIM(task)) = LOWER(TRIM(?))
        AND LOWER(TRIM(person)) = LOWER(TRIM(?))
        AND LOWER(TRIM(COALESCE(evidence, ''))) =
            LOWER(TRIM(COALESCE(?, '')))
    """, (task, person, evidence))
    exact = cursor.fetchone()
    if exact:
        return exact[0]

    cursor.execute("""
        SELECT id, task, evidence FROM commitments
        WHERE LOWER(TRIM(person)) = LOWER(TRIM(?))
    """, (person,))
    new_task_words = _normalized_words(task)
    new_evidence = " ".join(re.findall(r"[a-z0-9]+", (evidence or "").lower()))
    candidates = []
    for commitment_id, existing_task, existing_evidence in cursor.fetchall():
        old_task_words = _normalized_words(existing_task)
        if not new_task_words or not old_task_words:
            continue
        overlap = len(new_task_words & old_task_words) / min(
            len(new_task_words),
            len(old_task_words)
        )
        old_evidence = " ".join(
            re.findall(r"[a-z0-9]+", (existing_evidence or "").lower())
        )
        evidence_ratio = SequenceMatcher(
            None,
            new_evidence,
            old_evidence
        ).ratio()
        if overlap >= 0.8 and evidence_ratio >= 0.8:
            candidates.append((overlap * evidence_ratio, commitment_id))

    if not candidates:
        return None
    candidates.sort(reverse=True)
    if len(candidates) > 1 and candidates[0][0] == candidates[1][0]:
        return None
    return candidates[0][1]


def save_commitments(commitments, source="manual", model=None):
    conn = get_connection()
    cursor = conn.cursor()
    saved_ids = []

    try:
        for item in commitments:
            task = item.get("task")
            person = item.get("person")
            if not isinstance(task, str) or not task.strip():
                raise ValueError("Commitment task must be a non-empty string.")
            if not isinstance(person, str) or not person.strip():
                raise ValueError("Commitment person must be a non-empty string.")

            existing_id = _find_duplicate(
                cursor,
                task,
                person,
                item.get("evidence")
            )
            if existing_id is not None:
                confidence = item.get("confidence")
                context_required = item.get("context_required")
                cursor.execute("""
                    UPDATE commitments
                    SET source = CASE
                            WHEN source IS NULL OR TRIM(source) = '' OR source = 'manual'
                            THEN ?
                            ELSE source
                        END,
                        model = CASE
                            WHEN model IS NULL OR TRIM(model) = ''
                            THEN ?
                            ELSE model
                        END,
                        confidence = COALESCE(?, confidence),
                        context_required = COALESCE(?, context_required)
                    WHERE id = ?
                """, (
                    source,
                    model,
                    confidence,
                    (
                        int(bool(context_required))
                        if context_required is not None
                        else None
                    ),
                    existing_id
                ))
                saved_ids.append(existing_id)
                continue

            status = item.get("status", "pending")
            if status not in VALID_STATUSES:
                raise ValueError(f"Invalid commitment status: {status}")

            cursor.execute("""
                INSERT INTO commitments (
                    task, person, deadline, status, commitment_type,
                    evidence, confidence, context_required, source, model
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                task.strip(),
                person.strip(),
                item.get("deadline"),
                status,
                item.get("commitment_type"),
                item.get("evidence"),
                item.get("confidence", 0.0),
                int(bool(item.get("context_required", False))),
                source,
                model
            ))
            commitment_id = cursor.lastrowid
            saved_ids.append(commitment_id)
            _record_history(
                cursor,
                commitment_id,
                new_status=status,
                new_deadline=item.get("deadline"),
                reason="Commitment created"
            )

        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    print("Commitments saved successfully!")
    return saved_ids


def get_all_commitments():
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(f"""
            SELECT {", ".join(COMMITMENT_COLUMNS)}
            FROM commitments
            ORDER BY id DESC
        """)
        return cursor.fetchall()
    finally:
        conn.close()


def get_commitment_by_id(commitment_id):
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            f"""
            SELECT {", ".join(COMMITMENT_COLUMNS)},
                   COALESCE(
                       (
                           SELECT MAX(changed_at)
                           FROM commitment_history
                           WHERE commitment_id = commitments.id
                               AND new_status = 'completed'
                       ),
                       CASE WHEN status = 'completed' THEN updated_at END
                   ) AS completed_at
            FROM commitments
            WHERE id = ?
            """,
            (commitment_id,)
        )
        row = cursor.fetchone()
        if row is None:
            return None
        record = dict(zip((*COMMITMENT_COLUMNS, "completed_at"), row))
        record["is_pinned"] = bool(record["is_pinned"])
        return record
    finally:
        conn.close()


def list_commitments(
    search=None,
    person=None,
    status=None,
    deadline_type=None,
    is_pinned=None,
    limit=100,
    offset=0
):
    if limit < 1 or limit > 500:
        raise ValueError("limit must be between 1 and 500.")
    if offset < 0:
        raise ValueError("offset must be non-negative.")
    if status is not None and status not in VALID_STATUSES:
        raise ValueError(f"Invalid commitment status: {status}")
    if deadline_type not in (None, "with", "without"):
        raise ValueError("deadline_type must be 'with' or 'without'.")

    conditions = []
    parameters: list[Any] = []
    if search:
        conditions.append(
            "(task LIKE ? OR person LIKE ? OR evidence LIKE ?)"
        )
        value = f"%{search}%"
        parameters.extend((value, value, value))
    if person:
        conditions.append("LOWER(person) = LOWER(?)")
        parameters.append(person)
    if status:
        conditions.append("status = ?")
        parameters.append(status)
    if deadline_type == "with":
        conditions.append("TRIM(COALESCE(deadline, '')) != ''")
    elif deadline_type == "without":
        conditions.append("TRIM(COALESCE(deadline, '')) = ''")
    if is_pinned is not None:
        conditions.append("is_pinned = ?")
        parameters.append(int(is_pinned))

    where_clause = (
        "WHERE " + " AND ".join(conditions)
        if conditions
        else ""
    )
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            f"""
            SELECT {", ".join(COMMITMENT_COLUMNS)},
                   COALESCE(
                       (
                           SELECT MAX(changed_at)
                           FROM commitment_history
                           WHERE commitment_id = commitments.id
                               AND new_status = 'completed'
                       ),
                       CASE WHEN status = 'completed' THEN updated_at END
                   ) AS completed_at
            FROM commitments
            {where_clause}
            ORDER BY id DESC
            LIMIT ? OFFSET ?
            """,
            (*parameters, limit, offset)
        )
        records = [
            dict(zip((*COMMITMENT_COLUMNS, "completed_at"), row))
            for row in cursor.fetchall()
        ]
        for record in records:
            record["is_pinned"] = bool(record["is_pinned"])
        return records
    finally:
        conn.close()


def search_commitments(query, limit=100, offset=0):
    return list_commitments(
        search=query,
        limit=limit,
        offset=offset
    )


def get_people():
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT DISTINCT person
            FROM commitments
            WHERE TRIM(COALESCE(person, '')) != ''
            ORDER BY person COLLATE NOCASE
        """)
        return [row[0] for row in cursor.fetchall()]
    finally:
        conn.close()


def set_commitment_pinned(commitment_id, is_pinned):
    if not isinstance(is_pinned, bool):
        raise ValueError("is_pinned must be a boolean.")

    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE commitments SET is_pinned = ? WHERE id = ?",
            (int(is_pinned), commitment_id)
        )
        if cursor.rowcount == 0:
            raise ValueError(f"Commitment {commitment_id} was not found.")
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    return get_commitment_by_id(commitment_id)


def delete_commitment(commitment_id):
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "DELETE FROM commitments WHERE id = ?",
            (commitment_id,)
        )
        if cursor.rowcount == 0:
            raise ValueError(f"Commitment {commitment_id} was not found.")
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_recent_extracted_count(days=7):
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT COUNT(*)
            FROM commitments
            WHERE LOWER(COALESCE(source, 'manual')) != 'manual'
                AND created_at >= datetime('now', ?)
        """, (f"-{int(days)} days",))
        return cursor.fetchone()[0]
    finally:
        conn.close()


def get_weekly_progress():
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            WITH RECURSIVE days(day, step) AS (
                SELECT date('now', '-6 days'), 0
                UNION ALL
                SELECT date(day, '+1 day'), step + 1
                FROM days
                WHERE step < 6
            )
            SELECT
                day,
                (
                    SELECT COUNT(*)
                    FROM commitments
                    WHERE date(created_at) = days.day
                        AND status = 'pending'
                ) AS pending,
                (
                    SELECT COUNT(*)
                    FROM commitment_history
                    WHERE date(changed_at) = days.day
                        AND new_status = 'completed'
                        AND (old_status IS NULL OR old_status != 'completed')
                ) AS completed
            FROM days
            ORDER BY day
        """)
        return [
            {"date": day, "pending": pending, "completed": completed}
            for day, pending, completed in cursor.fetchall()
        ]
    finally:
        conn.close()


def update_status(commitment_id, new_status, reason=None):
    if new_status not in VALID_STATUSES:
        raise ValueError("Invalid status!")

    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "SELECT status, deadline FROM commitments WHERE id = ?",
            (commitment_id,)
        )
        existing = cursor.fetchone()
        if existing is None:
            raise ValueError(f"Commitment {commitment_id} was not found.")

        old_status, deadline = existing
        if old_status != new_status:
            cursor.execute("""
                UPDATE commitments
                SET status = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (new_status, commitment_id))
            _record_history(
                cursor,
                commitment_id,
                old_status=old_status,
                new_status=new_status,
                old_deadline=deadline,
                new_deadline=deadline,
                reason=reason
            )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    print("Commitment status updated!")


def update_deadline(commitment_id, new_deadline, reason=None):
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "SELECT status, deadline FROM commitments WHERE id = ?",
            (commitment_id,)
        )
        existing = cursor.fetchone()
        if existing is None:
            raise ValueError(f"Commitment {commitment_id} was not found.")

        status, old_deadline = existing
        if old_deadline != new_deadline:
            cursor.execute("""
                UPDATE commitments
                SET deadline = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (new_deadline, commitment_id))
            _record_history(
                cursor,
                commitment_id,
                old_status=status,
                new_status=status,
                old_deadline=old_deadline,
                new_deadline=new_deadline,
                reason=reason or "Deadline updated"
            )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    return get_commitment_by_id(commitment_id)


def get_commitment_history(commitment_id):
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, commitment_id, old_status, new_status,
                   old_deadline, new_deadline, reason, changed_at
            FROM commitment_history
            WHERE commitment_id = ?
            ORDER BY id ASC
        """, (commitment_id,))
        columns = [column[0] for column in cursor.description]
        return [
            dict(zip(columns, row))
            for row in cursor.fetchall()
        ]
    finally:
        conn.close()


def get_statistics():
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT
                COUNT(*) AS total,
                SUM(CASE WHEN status = 'pending' THEN 1 ELSE 0 END) AS pending,
                SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END) AS completed,
                SUM(CASE WHEN status = 'overdue' THEN 1 ELSE 0 END) AS overdue,
                SUM(CASE WHEN status = 'cancelled' THEN 1 ELSE 0 END) AS cancelled,
                SUM(CASE WHEN status = 'updated' THEN 1 ELSE 0 END) AS updated,
                SUM(CASE WHEN commitment_type = 'tentative' THEN 1 ELSE 0 END)
                    AS tentative
            FROM commitments
        """)
        row = cursor.fetchone()
        columns = [column[0] for column in cursor.description]
        return {
            key: value or 0
            for key, value in zip(columns, row)
        }
    finally:
        conn.close()
