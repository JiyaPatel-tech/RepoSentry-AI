
import pytest

from app.services.code_chunker import chunk_source_code


def test_chunks_preserve_file_path_and_line_numbers():
    source = "\n".join(f"line {i}" for i in range(1, 12))

    chunks = chunk_source_code(
        source,
        file_path="src/example.py",
        chunk_size=5,
        overlap=2,
    )

    assert len(chunks) == 3
    assert chunks[0].start_line == 1
    assert chunks[0].end_line == 5
    assert chunks[1].start_line == 4
    assert chunks[1].end_line == 8
    assert chunks[2].start_line == 7
    assert chunks[2].end_line == 11
    assert chunks[0].file_path == "src/example.py"


def test_empty_source_returns_no_chunks():
    assert chunk_source_code("", "empty.py") == []


def test_chunk_hash_is_sha256():
    chunks = chunk_source_code("print('hello')", "hello.py")

    assert len(chunks[0].content_hash) == 64


def test_invalid_chunk_size_is_rejected():
    with pytest.raises(ValueError):
        chunk_source_code("hello", "hello.py", chunk_size=0)


def test_invalid_overlap_is_rejected():
    with pytest.raises(ValueError):
        chunk_source_code("hello", "hello.py", chunk_size=5, overlap=5)


def test_structure_aware_chunking_preserves_function():
    source = """import os

def calculate_total(items):
    total = 0
    for item in items:
        total += item
    return total

def another_function():
    return True
"""

    chunks = chunk_source_code(
        source,
        "example.py",
        structure_aware=True,
    )

    function_chunks = [
        chunk for chunk in chunks
        if chunk.symbol_name == "calculate_total"
    ]

    assert len(function_chunks) == 1
    assert "def calculate_total" in function_chunks[0].content
    assert "return total" in function_chunks[0].content
    assert function_chunks[0].symbol_type == "function"


def test_structure_aware_chunking_preserves_class_and_method():
    source = """class Calculator:
    def add(self, a, b):
        return a + b

    def subtract(self, a, b):
        return a - b
"""

    chunks = chunk_source_code(
        source,
        "calculator.py",
        structure_aware=True,
    )

    method_chunks = [
        chunk for chunk in chunks
        if chunk.symbol_name == "Calculator.add"
    ]

    assert len(method_chunks) == 1
    assert "return a + b" in method_chunks[0].content


def test_structure_aware_chunking_falls_back_for_invalid_python():
    source = "def broken(:\n    pass"

    chunks = chunk_source_code(
        source,
        "broken.py",
        chunk_size=5,
        overlap=1,
        structure_aware=True,
    )

    assert len(chunks) == 1
    assert chunks[0].symbol_name is None


def test_structure_aware_mode_uses_fixed_chunks_for_other_languages():
    source = "\n".join(f"line {i}" for i in range(1, 12))

    chunks = chunk_source_code(
        source,
        "example.js",
        chunk_size=5,
        overlap=2,
        structure_aware=True,
    )

    assert len(chunks) == 3
    assert chunks[0].start_line == 1
    assert chunks[1].start_line == 4
    assert chunks[2].start_line == 7
