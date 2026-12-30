import json
import sqlite3
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
FIXTURES = PROJECT_ROOT / "tests/fixtures/Active_Recall"


def run_cli(tmp_path, *args):
    return subprocess.run(
        [
            sys.executable,
            str(PROJECT_ROOT / "main.py"),
            *map(str, args),
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=True,
    )


def prepare_questions(tmp_path):
    run_cli(tmp_path, "init")
    run_cli(tmp_path, "sync", FIXTURES)

    with sqlite3.connect(tmp_path / "active_recall.db") as conn:
        conn.execute("UPDATE questions SET cooldown_until = NULL")


def test_init(tmp_path):
    run_cli(tmp_path, "init")

    assert (tmp_path / "active_recall.db").exists()


def test_sync(tmp_path):
    run_cli(tmp_path, "init")
    run_cli(tmp_path, "sync", FIXTURES)

    with sqlite3.connect(tmp_path / "active_recall.db") as conn:
        count = conn.execute("SELECT COUNT(*) FROM questions").fetchone()[0]

    assert count == 2


def test_next_no_eligible_questions(tmp_path):
    run_cli(tmp_path, "init")

    result = run_cli(tmp_path, "next", FIXTURES)

    assert json.loads(result.stdout) is None


def test_next_eligible_question(tmp_path):
    prepare_questions(tmp_path)

    result = run_cli(tmp_path, "next", FIXTURES)
    question = json.loads(result.stdout)

    assert question["id"]
    assert question["question"]
    assert question["answer"]


def test_review(tmp_path):
    prepare_questions(tmp_path)

    result = run_cli(tmp_path, "next", FIXTURES)
    question = json.loads(result.stdout)

    result = run_cli(tmp_path, "review", question["id"], "remembered")

    assert json.loads(result.stdout)["success"] is True

    with sqlite3.connect(tmp_path / "active_recall.db") as conn:
        weight = conn.execute(
            "SELECT weight FROM questions WHERE id = ?",
            (question["id"],),
        ).fetchone()[0]

        history_count = conn.execute("SELECT COUNT(*) FROM review_history").fetchone()[
            0
        ]

    assert weight == 3
    assert history_count == 1

    result = run_cli(tmp_path, "next", FIXTURES)
    next_question = json.loads(result.stdout)

    assert next_question["id"] != question["id"]


def test_skip_review(tmp_path):
    prepare_questions(tmp_path)

    first = json.loads(run_cli(tmp_path, "next", FIXTURES).stdout)

    second = json.loads(run_cli(tmp_path, "next", FIXTURES).stdout)

    assert first == second

    with sqlite3.connect(tmp_path / "active_recall.db") as conn:
        history_count = conn.execute("SELECT COUNT(*) FROM review_history").fetchone()[
            0
        ]

        weight = conn.execute(
            "SELECT weight FROM questions WHERE id = ?",
            (first["id"],),
        ).fetchone()[0]

    assert history_count == 0
    assert weight == 5
