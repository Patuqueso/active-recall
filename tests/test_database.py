import pytest
import database
from datetime import datetime, timedelta, timezone


@pytest.fixture(autouse=True)
def test_database(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    database.initialize_database()


def test_register_question():
    database.register_question("TEST-001")

    question = database.get_question("TEST-001")

    assert question is not None
    assert question[0] == "TEST-001"
    assert question[1] == 5
    assert question[3] is None

    cooldown_until = datetime.strptime(question[4], "%Y-%m-%d %H:%M:%S").replace(
        tzinfo=timezone.utc
    )

    expected_cooldown = datetime.now(timezone.utc) + timedelta(days=1)

    assert abs((cooldown_until - expected_cooldown).total_seconds()) < 5


def test_register_existing_question():
    database.register_question("TEST-001")
    database.review_question("TEST-001", "forgotten")

    original_question = database.get_question("TEST-001")

    database.register_question("TEST-001")

    updated_question = database.get_question("TEST-001")

    assert original_question == updated_question


def test_review_forgotten_question():
    database.register_question("TEST-001")
    database.review_question("TEST-001", "forgotten")

    question = database.get_question("TEST-001")

    assert question[1] == 7
    assert question[3] is not None

    last_reviewed = datetime.strptime(question[3], "%Y-%m-%d %H:%M:%S")
    cooldown_until = datetime.strptime(question[4], "%Y-%m-%d %H:%M:%S")

    assert cooldown_until - last_reviewed == timedelta(hours=12)


def test_review_remembered_question():
    database.register_question("TEST-002")
    database.review_question("TEST-002", "remembered")

    question = database.get_question("TEST-002")

    assert question[1] == 3
    assert question[3] is not None

    last_reviewed = datetime.strptime(question[3], "%Y-%m-%d %H:%M:%S")
    cooldown_until = datetime.strptime(question[4], "%Y-%m-%d %H:%M:%S")

    assert cooldown_until - last_reviewed == timedelta(days=3)


def test_review_partial_question():
    database.register_question("TEST-003")
    database.review_question("TEST-003", "partial")

    question = database.get_question("TEST-003")

    assert question[1] == 5
    assert question[3] is not None

    last_reviewed = datetime.strptime(question[3], "%Y-%m-%d %H:%M:%S")
    cooldown_until = datetime.strptime(question[4], "%Y-%m-%d %H:%M:%S")

    assert cooldown_until - last_reviewed == timedelta(days=1)


def test_weight_upper_boundary():
    database.register_question("TEST-004")
    for _ in range(3):
        database.review_question("TEST-004", "forgotten")

    question = database.get_question("TEST-004")

    assert question[1] == 10


def test_weight_lower_boundary():
    database.register_question("TEST-004")
    for _ in range(3):
        database.review_question("TEST-004", "remembered")

    question = database.get_question("TEST-004")

    assert question[1] == 1


def test_review_invalid_result():
    database.register_question("TEST-005")

    with pytest.raises(ValueError, match="Invalid review result"):
        database.review_question("TEST-005", "bananna")


def test_review_nonexistent_question():
    with pytest.raises(ValueError, match="Question not found"):
        database.review_question("apple", "remembered")


def test_review_history_record():
    database.register_question("TEST-006")
    database.review_question("TEST-006", "forgotten")

    review_history = database.get_review_history("TEST-006")

    assert len(review_history) == 1
    assert review_history[0][1] == "TEST-006"
    assert review_history[0][2] == "forgotten"
    assert review_history[0][3] == 5
    assert review_history[0][4] == 7

    question = database.get_question("TEST-006")

    assert question[3] == review_history[0][5]


def test_get_review_history_filter():
    database.register_question("TEST-007")
    database.review_question("TEST-007", "forgotten")
    database.review_question("TEST-007", "remembered")

    database.register_question("TEST-008")
    database.review_question("TEST-008", "partial")

    review_history = database.get_review_history("TEST-007")

    assert len(review_history) == 2
    assert review_history[0][1] == "TEST-007"
    assert review_history[0][2] == "remembered"
    assert review_history[1][1] == "TEST-007"
    assert review_history[1][2] == "forgotten"

    review_history = database.get_review_history()

    assert len(review_history) == 3
    assert review_history[0][1] == "TEST-008"
    assert review_history[0][2] == "partial"
    assert review_history[1][1] == "TEST-007"
    assert review_history[1][2] == "remembered"
    assert review_history[2][1] == "TEST-007"
    assert review_history[2][2] == "forgotten"

    review_history = database.get_review_history("TEST-008")
    assert len(review_history) == 1
    assert review_history[0][1] == "TEST-008"
    assert review_history[0][2] == "partial"

    review_history = database.get_review_history("")

    assert review_history == []


def test_get_next_question_no_eligible_questions():
    assert database.get_next_question() is None

    database.register_question("TEST-009")

    assert database.get_next_question() is None


def test_get_next_question_highest_eligible_weight():
    database.register_question("TEST-009")
    database.register_question("TEST-010")
    database.register_question("TEST-011")

    conn = database.get_connection()

    try:
        conn.execute("""
            UPDATE questions
            SET weight = 5, cooldown_until = '2000-01-01 00:00:00'
            WHERE id = 'TEST-009'
        """)

        conn.execute("""
            UPDATE questions
            SET weight = 8, cooldown_until = '2000-01-01 00:00:00'
            WHERE id = 'TEST-010'
        """)

        conn.execute("""
            UPDATE questions
            SET weight = 10, cooldown_until = '2999-01-01 00:00:00'
            WHERE id = 'TEST-011'
        """)

        conn.commit()
    finally:
        conn.close()

    question = database.get_next_question()

    assert question is not None
    assert question[0] == "TEST-010"
    assert question[1] == 8


def test_get_next_question_review_date_priority():
    database.register_question("TEST-009")
    database.register_question("TEST-010")
    database.register_question("TEST-011")

    conn = database.get_connection()

    try:
        conn.execute("""
            UPDATE questions
            SET cooldown_until = '2000-01-01 00:00:00'
        """)

        conn.execute("""
            UPDATE questions
            SET last_reviewed_at = '2000-01-02 00:00:00'
            WHERE id = 'TEST-009'
        """)

        conn.execute("""
            UPDATE questions
            SET last_reviewed_at = '2000-01-01 00:00:00'
            WHERE id = 'TEST-010'
        """)

        conn.commit()

        question = database.get_next_question()

        assert question is not None
        assert question[0] == "TEST-011"

        conn.execute("""
            UPDATE questions
            SET last_reviewed_at = '2000-01-03 00:00:00'
            WHERE id = 'TEST-011'
        """)

        conn.commit()

        question = database.get_next_question()

        assert question is not None
        assert question[0] == "TEST-010"

    finally:
        conn.close()


def test_get_next_question_tie_breakers():
    database.register_question("TEST-010")
    database.register_question("TEST-009")

    conn = database.get_connection()

    try:
        conn.execute("""
            UPDATE questions
            SET cooldown_until = '2000-01-01 00:00:00'
        """)

        conn.execute("""
            UPDATE questions
            SET created_at = '2000-01-01 00:00:00'
            WHERE id = 'TEST-010'
        """)

        conn.execute("""
            UPDATE questions
            SET created_at = '2000-01-02 00:00:00'
            WHERE id = 'TEST-009'
        """)

        conn.commit()

        question = database.get_next_question()

        assert question is not None
        assert question[0] == "TEST-010"

        conn.execute("""
            UPDATE questions
            SET created_at = '2000-01-01 00:00:00'
        """)

        conn.commit()

        question = database.get_next_question()

        assert question is not None
        assert question[0] == "TEST-009"

    finally:
        conn.close()


def test_deactivate_missing_questions():

    database.register_question("TEST-012")
    database.register_question("TEST-013")

    database.deactivate_missing_questions(["TEST-013"])
    question = database.get_question("TEST-012")
    assert question is not None
    assert question[5] == 0

    question = database.get_question("TEST-013")
    assert question is not None
    assert question[5] == 1


def test_deactivate_missing_questions_empty_list():
    database.register_question("TEST-014")
    database.register_question("TEST-015")

    database.deactivate_missing_questions([])
    question = database.get_question("TEST-014")
    assert question is not None
    assert question[5] == 0

    question = database.get_question("TEST-015")
    assert question is not None
    assert question[5] == 0


def test_reactivate_question_preserves_state():
    database.register_question("TEST-016")
    database.review_question("TEST-016", "forgotten")

    question_before_deactivation = database.get_question("TEST-016")
    history_before_deactivation = database.get_review_history("TEST-016")

    assert len(history_before_deactivation) == 1

    database.deactivate_missing_questions([])

    question_after_deactivation = database.get_question("TEST-016")
    assert question_after_deactivation is not None
    assert question_after_deactivation[5] == 0

    database.register_question("TEST-016")

    question_after_reactivation = database.get_question("TEST-016")
    assert question_after_reactivation is not None
    assert question_after_reactivation == question_before_deactivation

    history_after_reactivation = database.get_review_history("TEST-016")
    assert history_after_reactivation is not None
    assert history_after_reactivation == history_before_deactivation


def test_get_next_question_excludes_inactive_questions():

    database.register_question("TEST-017")
    database.register_question("TEST-018")

    conn = database.get_connection()

    try:
        database.review_question("TEST-017", "forgotten")

        conn.execute("""
                UPDATE questions
                SET cooldown_until = NULL
                WHERE id = 'TEST-017'
                """)

        conn.execute("""
                UPDATE questions
                SET cooldown_until = NULL
                WHERE id = 'TEST-018'
                """)

        conn.commit()

        database.deactivate_missing_questions(["TEST-018"])

        next_question = database.get_next_question()

        assert next_question is not None
        assert next_question[0] == "TEST-018"
    finally:
        conn.close()
