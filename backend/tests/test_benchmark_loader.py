
import json

import pytest

from evaluation.benchmark_loader import load_benchmark


def write_benchmark(tmp_path, data):
    benchmark_path = tmp_path / "benchmark.json"
    benchmark_path.write_text(
        json.dumps(data),
        encoding="utf-8",
    )
    return benchmark_path


def test_load_valid_file_level_benchmark(tmp_path):
    data = {
        "repository_id": 5,
        "index_version": "ast_v2",
        "queries": [
            {
                "query": "How does authentication work?",
                "relevance_type": "file",
                "relevant_files": ["src/auth.py"],
            }
        ],
    }

    path = write_benchmark(tmp_path, data)

    result = load_benchmark(path)

    assert result == data


def test_load_valid_function_level_benchmark(tmp_path):
    data = {
        "repository_id": 8,
        "index_version": "ast_v2",
        "queries": [
            {
                "query": "How does the CNN perform classification?",
                "relevance_type": "function",
                "relevant_functions": [
                    {
                        "file_path": "src/model.py",
                        "symbol_name": "BloodCellCNN.forward",
                    }
                ],
            }
        ],
    }

    path = write_benchmark(tmp_path, data)

    result = load_benchmark(path)

    assert result == data


def test_reject_invalid_repository_id(tmp_path):
    data = {
        "repository_id": 0,
        "index_version": "ast_v2",
        "queries": [
            {
                "query": "Authentication",
                "relevance_type": "file",
                "relevant_files": ["src/auth.py"],
            }
        ],
    }

    path = write_benchmark(tmp_path, data)

    with pytest.raises(ValueError, match="repository_id"):
        load_benchmark(path)


def test_reject_empty_queries(tmp_path):
    data = {
        "repository_id": 5,
        "index_version": "ast_v2",
        "queries": [],
    }

    path = write_benchmark(tmp_path, data)

    with pytest.raises(ValueError, match="at least one query"):
        load_benchmark(path)


def test_reject_missing_relevant_files(tmp_path):
    data = {
        "repository_id": 5,
        "index_version": "ast_v2",
        "queries": [
            {
                "query": "Authentication",
                "relevance_type": "file",
                "relevant_files": [],
            }
        ],
    }

    path = write_benchmark(tmp_path, data)

    with pytest.raises(ValueError, match="relevant_files"):
        load_benchmark(path)


def test_reject_incomplete_function_identity(tmp_path):
    data = {
        "repository_id": 8,
        "index_version": "ast_v2",
        "queries": [
            {
                "query": "CNN forward pass",
                "relevance_type": "function",
                "relevant_functions": [
                    {
                        "file_path": "src/model.py",
                        "symbol_name": "",
                    }
                ],
            }
        ],
    }

    path = write_benchmark(tmp_path, data)

    with pytest.raises(ValueError, match="incomplete function identity"):
        load_benchmark(path)


def test_reject_unsupported_relevance_type(tmp_path):
    data = {
        "repository_id": 5,
        "index_version": "ast_v2",
        "queries": [
            {
                "query": "Authentication",
                "relevance_type": "chunk",
            }
        ],
    }

    path = write_benchmark(tmp_path, data)

    with pytest.raises(ValueError, match="unsupported relevance_type"):
        load_benchmark(path)


def test_reject_missing_benchmark_file(tmp_path):
    missing_path = tmp_path / "missing.json"

    with pytest.raises(FileNotFoundError):
        load_benchmark(missing_path)
