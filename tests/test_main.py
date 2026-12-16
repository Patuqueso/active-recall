from datetime import datetime, timedelta, timezone
from pathlib import Path
from textwrap import dedent

import pytest
import database
from main import sync_questions

FIXTURE_PATH = Path(__file__).resolve().parent / "fixtures" / "Active_Recall"
EXPECTED_ENTRIES = {
    "c4b9df80-89e8-49b3-acd3-778e0f014b8e": {
        "question": "How is biological sex determined through haplodiploidy in ants?",
        "answer": "Unfertilized haploid eggs develop into males, while fertilized diploid eggs typically develop into females.",
    },
    "6362fcd3-e0d7-4a6c-9503-11037377c3a2": {
        "question": "What is the difference  between haploid and diploid organisms?",
        "answer": "Haploid organisms have one set of chromosomes, while diploid organisms have two sets.",
    },
}


@pytest.fixture(autouse=True)
def test_database(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    database.initialize_database()


def test_sync_questions_returns_entries():
    entries = sync_questions(FIXTURE_PATH)

    assert entries == EXPECTED_ENTRIES


def test_sync_questions_registers_entries():
    sync_questions(FIXTURE_PATH)

    for entry_id in EXPECTED_ENTRIES:
        question = database.get_question(entry_id)

        assert question is not None
        assert question[1] == 5
        assert question[3] is None

        created_at = datetime.strptime(question[2], "%Y-%m-%d %H:%M:%S")
        cooldown_until = datetime.strptime(question[4], "%Y-%m-%d %H:%M:%S")

        difference = cooldown_until - created_at

        assert abs((difference - timedelta(days=1)).total_seconds()) < 5


def test_sync_questions_preserves_existing_state():
    sync_questions(FIXTURE_PATH)

    database.review_question("c4b9df80-89e8-49b3-acd3-778e0f014b8e", "forgotten")
    database.review_question("6362fcd3-e0d7-4a6c-9503-11037377c3a2", "remembered")

    question_1_before = database.get_question("c4b9df80-89e8-49b3-acd3-778e0f014b8e")
    question_2_before = database.get_question("6362fcd3-e0d7-4a6c-9503-11037377c3a2")

    sync_questions(FIXTURE_PATH)

    question_1_after = database.get_question("c4b9df80-89e8-49b3-acd3-778e0f014b8e")
    question_2_after = database.get_question("6362fcd3-e0d7-4a6c-9503-11037377c3a2")

    assert question_1_before == question_1_after
    assert question_2_before == question_2_after


def test_sync_questions_deactivates_missing_questions(tmp_path):
    note = tmp_path / "example.md"

    note.write_text(dedent("""\
        ---
        tags:
            - active-recall
        ---

        ## Recall

        ### What is a haploid organism?
        ID: TEST-001
        **Answer:** 
        An organism with one set of chromosomes.
        

        ### What is a diploid organism?
        ID: TEST-002
        **Answer:** 
        An organism with two sets of chromosomes.
    """))

    sync_questions(tmp_path)

    question_1 = database.get_question("TEST-001")
    question_2 = database.get_question("TEST-002")

    assert question_1 is not None
    assert question_2 is not None
    assert question_1[5] == 1
    assert question_2[5] == 1

    note.write_text(dedent("""\
        ---
        tags:
            - active-recall
        ---

        ## Recall

        ### What is a haploid organism?
        ID: TEST-001
        **Answer:** 
        An organism with one set of chromosomes.
        """))

    sync_questions(tmp_path)

    question_1 = database.get_question("TEST-001")
    question_2 = database.get_question("TEST-002")

    assert question_1 is not None
    assert question_2 is not None
    assert question_1[5] == 1
    assert question_2[5] == 0
