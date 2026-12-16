import sqlite3
from datetime import datetime, timedelta, timezone


def get_connection():
    conn = sqlite3.connect("active_recall.db")
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def initialize_database():
    conn = get_connection()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS questions (
            id TEXT PRIMARY KEY NOT NULL,
            weight INTEGER NOT NULL DEFAULT 5
                CHECK(weight BETWEEN 1 AND 10),
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            last_reviewed_at TEXT,
            cooldown_until TEXT,
            is_active INTEGER NOT NULL DEFAULT 1
                CHECK(is_active IN (0, 1))  
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS review_history (
            id INTEGER PRIMARY KEY,
            question_id TEXT NOT NULL,
            result TEXT NOT NULL
                CHECK(result IN ('remembered', 'partial', 'forgotten')),
            previous_weight INTEGER NOT NULL
                CHECK(previous_weight BETWEEN 1 AND 10),
            new_weight INTEGER NOT NULL
                CHECK(new_weight BETWEEN 1 AND 10),
            reviewed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(question_id)
                REFERENCES questions(id) ON DELETE CASCADE
        )
    """)
    conn.commit()
    conn.close()


def register_question(question_id):
    conn = get_connection()

    cooldown_until = (datetime.now(timezone.utc) + timedelta(days=1)).strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    conn.execute(
        """
        INSERT INTO questions (id, cooldown_until)
        VALUES (?, ?)
        ON CONFLICT(id) DO UPDATE SET is_active = 1
        WHERE is_active = 0
        """,
        (question_id, cooldown_until),
    )

    conn.commit()
    conn.close()


# This is a function to get a question by its ID.
# It is not used in the main application flow but can be useful for testing or debugging purposes.
def get_question(question_id):
    conn = get_connection()

    try:
        cursor = conn.execute(
            """
            SELECT * FROM questions
            WHERE id = ?
            """,
            (question_id,),
        )

        return cursor.fetchone()

    finally:
        conn.close()


def get_next_question():
    conn = get_connection()

    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

    try:
        cursor = conn.execute(
            """
            SELECT *
            FROM questions
            WHERE (cooldown_until IS NULL OR cooldown_until <= ?)
                AND is_active = 1
            ORDER BY
                weight DESC,
                last_reviewed_at ASC,
                created_at ASC,
                id ASC
            LIMIT 1
            """,
            (now,),
        )

        return cursor.fetchone()

    finally:
        conn.close()


def review_question(question_id, result):
    if result not in ("remembered", "partial", "forgotten"):
        raise ValueError("Invalid review result")

    conn = get_connection()

    try:
        conn.execute("BEGIN IMMEDIATE")
        cursor = conn.execute(
            """
            SELECT weight FROM questions
            WHERE id = ?
        """,
            (question_id,),
        )

        question = cursor.fetchone()

        if question is None:
            raise ValueError("Question not found")

        previous_weight = question[0]
        now = datetime.now(timezone.utc)

        if result == "remembered":
            new_weight = max(1, previous_weight - 2)
            cooldown_until = now + timedelta(days=3)

        elif result == "partial":
            new_weight = previous_weight
            cooldown_until = now + timedelta(days=1)

        else:
            new_weight = min(10, previous_weight + 2)
            cooldown_until = now + timedelta(hours=12)

        reviewed_at = now.strftime("%Y-%m-%d %H:%M:%S")
        cooldown_at = cooldown_until.strftime("%Y-%m-%d %H:%M:%S")

        conn.execute(
            """
            UPDATE questions
            SET weight = ?,
                last_reviewed_at = ?,
                cooldown_until = ?
            WHERE id = ?
        """,
            (new_weight, reviewed_at, cooldown_at, question_id),
        )

        conn.execute(
            """
            INSERT INTO review_history (
                question_id,
                result,
                previous_weight,
                new_weight,
                reviewed_at
            )
            VALUES (?, ?, ?, ?, ?)
        """,
            (question_id, result, previous_weight, new_weight, reviewed_at),
        )

        conn.commit()
    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


def get_review_history(question_id=None):
    conn = get_connection()

    try:
        if question_id is not None:
            cursor = conn.execute(
                """
                SELECT * FROM review_history
                WHERE question_id = ?
                ORDER BY reviewed_at DESC, id DESC
            """,
                (question_id,),
            )
        else:
            cursor = conn.execute("""
                SELECT * FROM review_history
                ORDER BY reviewed_at DESC, id DESC
            """)

        return cursor.fetchall()

    finally:
        conn.close()


def deactivate_missing_questions(question_ids):
    conn = get_connection()

    try:
        placeholders = ", ".join(["?"] * len(question_ids))

        conn.execute(
            f"""
            UPDATE questions
            SET is_active = 0
            WHERE id NOT IN ({placeholders})
            AND is_active = 1
        """,
            question_ids,
        )

        conn.commit()
    finally:
        conn.close()
