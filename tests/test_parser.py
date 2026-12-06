from pathlib import Path
import pytest
from parser import parse_entries, load_entries


def test_parse_single_entry():
    section = """
### What is DNA?
ID: abc-123
**Answer:**
Genetic material.
"""

    result = parse_entries(section)
    assert result == {
        "abc-123": {
            "question": "What is DNA?",
            "answer": "Genetic material.",
        }
    }


def test_parse_multiline_answer():
    section = """
### What are the functions of DNA?
ID: abc-123
**Answer:**
Stores genetic information.

Provides instructions for protein synthesis.
    """
    result = parse_entries(section)
    assert result == {
        "abc-123": {
            "question": "What are the functions of DNA?",
            "answer": "Stores genetic information.\n\nProvides instructions for protein synthesis.",
        }
    }


def test_parse_missing_id():
    section = """
### What is DNA?
**Answer:**
Genetic material.
"""
    with pytest.raises(ValueError, match="ID must be specified before the answer."):
        parse_entries(section)


def test_parse_duplicate_id():
    section = """
### What is DNA?
ID: abc-123
**Answer:**
Genetic material.
### What is RNA?
ID: abc-123
**Answer:**
Ribonucleic acid.
"""

    with pytest.raises(ValueError, match="Duplicate ID found: abc-123"):
        parse_entries(section)


def test_parse_missing_answer():
    section = """
### What is DNA?
ID: abc-123
**Answer:**
"""
    with pytest.raises(ValueError, match="Answer cannot be empty."):
        parse_entries(section)


def test_parse_multiple_entries():
    section = """
### What is DNA?
ID: abc-123
**Answer:**
Genetic material.
### What is RNA?
ID: def-456
**Answer:**
Ribonucleic acid.
"""
    result = parse_entries(section)
    assert result == {
        "abc-123": {
            "question": "What is DNA?",
            "answer": "Genetic material.",
        },
        "def-456": {
            "question": "What is RNA?",
            "answer": "Ribonucleic acid.",
        },
    }


def test_load_entries():
    directory = Path("tests/fixtures/Active_Recall")
    result = load_entries(directory)
    assert len(result) == 2
    assert result == {
        "c4b9df80-89e8-49b3-acd3-778e0f014b8e": {
            "question": "How is biological sex determined through haplodiploidy in ants?",
            "answer": "Unfertilized haploid eggs develop into males, while fertilized diploid eggs typically develop into females.",
        },
        "6362fcd3-e0d7-4a6c-9503-11037377c3a2": {
            "question": "What is the difference  between haploid and diploid organisms?",
            "answer": "Haploid organisms have one set of chromosomes, while diploid organisms have two sets.",
        },
    }
