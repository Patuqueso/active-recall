from pathlib import Path
from database import (
    deactivate_missing_questions,
    register_question,
    initialize_database,
    get_next_question,
    review_question,
)
from parser import load_entries
import argparse
import json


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


def main():
    parser = argparse.ArgumentParser(description="Active Recall CLI")

    subparsers = parser.add_subparsers(
        dest="command",
        required=True,
    )

    subparsers.add_parser(
        "init",
        help="Initialize the database",
    )

    sync_parser = subparsers.add_parser(
        "sync",
        help="Synchronize active recall notes",
    )

    next_parser = subparsers.add_parser(
        "next",
        help="Retrieve the next eligible question",
    )

    review_parser = subparsers.add_parser(
        "review",
        help="Record a question review",
    )

    review_parser.add_argument("id")

    review_parser.add_argument(
        "result",
        choices=["remembered", "partial", "forgotten"],
    )

    sync_parser.add_argument("path", type=Path)
    next_parser.add_argument("path", type=Path)

    args = parser.parse_args()

    if args.command == "init":
        initialize_database()
        print("Database initialized.")

    elif args.command == "sync":
        entries = sync_questions(args.path)
        print(f"Synchronized {len(entries)} questions.")

    elif args.command == "next":
        entries = sync_questions(args.path)
        question = get_next_question()

        if question is None:
            print(json.dumps(None))
            return

        question_id = question[0]

        print(
            json.dumps(
                {
                    "id": question_id,
                    "question": entries[question_id]["question"],
                    "answer": entries[question_id]["answer"],
                }
            )
        )
    elif args.command == "review":
        review_question(args.id, args.result)

        print(
            json.dumps(
                {
                    "id": args.id,
                    "result": args.result,
                    "success": True,
                }
            )
        )


if __name__ == "__main__":
    main()
