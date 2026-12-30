from pathlib import Path
import sys
import yaml


def read_note(path: Path):
    content = path.read_text(encoding="utf-8")
    lines = content.splitlines()

    if not lines or lines[0].strip() != "---":
        return None

    for index in range(1, len(lines)):
        if lines[index].strip() == "---":
            metadata = yaml.safe_load("\n".join(lines[1:index])) or {}

            body = "\n".join(lines[index + 1 :])

            return metadata, body

    return None


def scan_notes(directory: Path) -> list[Path]:
    notes = []
    for path in directory.rglob("*.md"):
        if path.is_file():
            notes.append(path)
    return notes


def is_recall_note(metadata: dict) -> bool:
    tags = metadata.get("tags", [])

    if not isinstance(tags, list):
        return False

    return "active-recall" in tags


def extract_section(body: str, section: str) -> str:
    lines = body.splitlines()
    collecting = False
    result = []

    for line in lines:
        if line.strip() == f"## {section}":
            collecting = True
            continue

        if collecting:
            if line.startswith("## "):
                break

            result.append(line)

    return "\n".join(result).strip()


def save_entry(
    entries: dict[str, dict[str, str]],
    entry_id: str | None,
    question: str | None,
    answer: str,
):
    if entry_id is None and question is None:
        return
    if not entry_id or not entry_id.strip():
        raise ValueError("ID must be specified for each entry.")
    if entry_id in entries:
        raise ValueError(f"Duplicate ID found: {entry_id}")
    if question is None or not question.strip():
        raise ValueError("Question must be specified for each entry.")
    if not answer.strip():
        raise ValueError("Answer cannot be empty.")

    entries[entry_id] = {
        "question": question,
        "answer": answer.strip(),
    }


def parse_entries(section: str) -> dict[str, dict[str, str]]:
    entries = {}
    current_id = None
    current_question = None
    current_answer = []
    has_answer_started = False

    for line in section.splitlines():
        if line.startswith("### "):
            save_entry(entries, current_id, current_question, "\n".join(current_answer))
            current_answer = []
            current_id = None
            current_question = line[4:].strip()
            has_answer_started = False
        elif line.startswith("ID:"):
            if current_id is not None:
                raise ValueError("ID already specified for this question.")
            if current_question is None:
                raise ValueError("ID must be specified after the question.")
            current_id = line[3:].strip()
        elif line.startswith("**Answer:**"):
            has_answer_started = True
            continue
        elif line.strip() == "" and not has_answer_started:
            continue
        else:
            if current_id is None:
                raise ValueError("ID must be specified before the answer.")
            if not has_answer_started:
                raise ValueError("Answer must be specified after the question and ID.")
            current_answer.append(line.strip())

    save_entry(entries, current_id, current_question, "\n".join(current_answer))

    return entries


def load_entries(directory: Path) -> dict[str, dict[str, str]]:
    notes = scan_notes(directory)
    all_entries = {}
    for note in notes:
        print(f"Processing note: {note}", file=sys.stderr)
        result = read_note(note)
        if result is None:
            print(f"Failed to read note: {note}", file=sys.stderr)
            continue
        metadata, body = result

        if is_recall_note(metadata):
            section = extract_section(body, "Recall")
            entries = parse_entries(section)

            for entry_id, entry in entries.items():
                if entry_id in all_entries:
                    raise ValueError(f"Duplicate ID found across notes: {entry_id}")

                all_entries[entry_id] = entry
    return all_entries


if __name__ == "__main__":
    entries = load_entries(Path("tests/fixtures/Active_Recall"))

    print(entries)
    print(f"Total questions: {len(entries)}")
