
import json
from pathlib import Path
from typing import Any


SUPPORTED_RELEVANCE_TYPES = {"file", "function"}


def load_benchmark(benchmark_path: str | Path) -> dict[str, Any]:
    """Load and validate a repository retrieval benchmark."""

    path = Path(benchmark_path)

    if not path.is_file():
        raise FileNotFoundError(
            f"Benchmark file not found: {path}"
        )

    with path.open("r", encoding="utf-8-sig") as benchmark_file:
        benchmark = json.load(benchmark_file)

    if not isinstance(benchmark, dict):
        raise ValueError("Benchmark must be a JSON object.")

    repository_id = benchmark.get("repository_id")

    if (
        not isinstance(repository_id, int)
        or isinstance(repository_id, bool)
        or repository_id <= 0
    ):
        raise ValueError(
            "repository_id must be a positive integer."
        )

    index_version = benchmark.get("index_version")

    if not isinstance(index_version, str) or not index_version.strip():
        raise ValueError(
            "index_version must be a non-empty string."
        )

    queries = benchmark.get("queries")

    if not isinstance(queries, list) or not queries:
        raise ValueError(
            "Benchmark must contain at least one query."
        )

    for index, item in enumerate(queries, start=1):
        if not isinstance(item, dict):
            raise ValueError(
                f"Query {index} must be a JSON object."
            )

        query = item.get("query")

        if not isinstance(query, str) or not query.strip():
            raise ValueError(
                f"Query {index} must contain a non-empty query."
            )

        relevance_type = item.get("relevance_type")

        if relevance_type not in SUPPORTED_RELEVANCE_TYPES:
            raise ValueError(
                f"Query {index} has unsupported relevance_type: "
                f"{relevance_type}"
            )

        if relevance_type == "file":
            relevant_files = item.get("relevant_files")

            if not isinstance(relevant_files, list) or not relevant_files:
                raise ValueError(
                    f"Query {index} must contain relevant_files."
                )

            if not all(
                isinstance(file_path, str) and file_path.strip()
                for file_path in relevant_files
            ):
                raise ValueError(
                    f"Query {index} contains an invalid file path."
                )

            if "relevant_functions" in item:
                raise ValueError(
                    f"Query {index} cannot contain relevant_functions "
                    "when relevance_type is 'file'."
                )

        elif relevance_type == "function":
            relevant_functions = item.get("relevant_functions")

            if (
                not isinstance(relevant_functions, list)
                or not relevant_functions
            ):
                raise ValueError(
                    f"Query {index} must contain relevant_functions."
                )

            for function in relevant_functions:
                if not isinstance(function, dict):
                    raise ValueError(
                        f"Query {index} contains an invalid function label."
                    )

                file_path = function.get("file_path")
                symbol_name = function.get("symbol_name")

                if (
                    not isinstance(file_path, str)
                    or not file_path.strip()
                    or not isinstance(symbol_name, str)
                    or not symbol_name.strip()
                ):
                    raise ValueError(
                        f"Query {index} contains an incomplete "
                        "function identity."
                    )

            if "relevant_files" in item:
                raise ValueError(
                    f"Query {index} cannot contain relevant_files "
                    "when relevance_type is 'function'."
                )

    return benchmark
