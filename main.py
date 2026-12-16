from pathlib import Path
from database import deactivate_missing_questions, register_question
from parser import load_entries


def sync_questions(path: Path) -> dict[str, dict[str, str]]:
    if not path.exists():
        raise FileNotFoundError(f"Path does not exist: {path}")

    if not path.is_dir():
        raise NotADirectoryError(f"Path is not a directory: {path}")

    loaded_entries = load_entries(path)

    active_question_ids = list(loaded_entries.keys())

    for key in active_question_ids:
        register_question(key)

    deactivate_missing_questions(active_question_ids)

    return loaded_entries
