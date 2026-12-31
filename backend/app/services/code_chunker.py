
import ast
from dataclasses import dataclass
from hashlib import sha256


@dataclass(frozen=True)
class CodeChunk:
    file_path: str
    start_line: int
    end_line: int
    content: str
    content_hash: str
    symbol_name: str | None = None
    symbol_type: str | None = None


def _create_chunk(
    lines: list[str],
    file_path: str,
    start_line: int,
    end_line: int,
    symbol_name: str | None = None,
    symbol_type: str | None = None,
) -> CodeChunk:
    content = "\n".join(lines[start_line - 1:end_line])
    return CodeChunk(
        file_path=file_path,
        start_line=start_line,
        end_line=end_line,
        content=content,
        content_hash=sha256(content.encode("utf-8")).hexdigest(),
        symbol_name=symbol_name,
        symbol_type=symbol_type,
    )


def _fixed_chunks(
    source_code: str,
    file_path: str,
    chunk_size: int,
    overlap: int,
) -> list[CodeChunk]:
    lines = source_code.splitlines()
    chunks = []
    step = chunk_size - overlap

    for start_index in range(0, len(lines), step):
        end_index = min(start_index + chunk_size, len(lines))

        if not "\n".join(lines[start_index:end_index]).strip():
            continue

        chunks.append(
            _create_chunk(
                lines, file_path, start_index + 1, end_index
            )
        )

        if end_index == len(lines):
            break

    return chunks


def _split_large_region(
    lines: list[str],
    file_path: str,
    start_line: int,
    end_line: int,
    chunk_size: int,
    overlap: int,
    symbol_name: str,
    symbol_type: str,
) -> list[CodeChunk]:
    chunks = []
    step = chunk_size - overlap

    for start in range(start_line, end_line + 1, step):
        end = min(start + chunk_size - 1, end_line)

        chunks.append(
            _create_chunk(
                lines,
                file_path,
                start,
                end,
                symbol_name,
                symbol_type,
            )
        )

        if end == end_line:
            break

    return chunks


def chunk_source_code(
    source_code: str,
    file_path: str,
    chunk_size: int = 80,
    overlap: int = 10,
    structure_aware: bool = False,
) -> list[CodeChunk]:
    """
    Split source code into chunks.

    When structure_aware=True, preserve Python classes and functions
    where possible. Other files and invalid Python use fixed chunks.
    """
    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than zero")

    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap must be between 0 and chunk_size - 1")

    if not file_path.strip():
        raise ValueError("file_path cannot be empty")

    lines = source_code.splitlines()

    if not lines:
        return []

    if not structure_aware or not file_path.lower().endswith(".py"):
        return _fixed_chunks(source_code, file_path, chunk_size, overlap)

    try:
        tree = ast.parse(source_code)
    except SyntaxError:
        return _fixed_chunks(source_code, file_path, chunk_size, overlap)

    regions = []
    class_ranges = []

    def visit(node, parent_name=None):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.ClassDef):
                class_ranges.append((child.lineno, child.end_lineno))
                name = (
                    f"{parent_name}.{child.name}"
                    if parent_name else child.name
                )

                # Index methods individually rather than duplicating
                # the complete class and its methods.
                visit(child, name)

            elif isinstance(
                child,
                (ast.FunctionDef, ast.AsyncFunctionDef),
            ):
                name = (
                    f"{parent_name}.{child.name}"
                    if parent_name else child.name
                )

                regions.append((
                    child.lineno,
                    child.end_lineno,
                    name,
                    "function",
                ))

                # Also discover nested functions.
                visit(child, name)

    visit(tree)


    # Prefer the smallest logical regions: methods/functions
    # instead of duplicating their entire containing class.
    regions = [
        region for region in regions
        if region[1] is not None
    ]
    regions.sort(key=lambda region: (region[0], region[1] - region[0]))

    chunks = []
    covered_lines = {
    line
    for start, end in class_ranges
    for line in range(start, end + 1)
    }

    for start, end, name, kind in regions:
        if end - start + 1 > chunk_size:
            region_chunks = _split_large_region(
                lines,
                file_path,
                start,
                end,
                chunk_size,
                overlap,
                name,
                kind,
            )
        else:
            region_chunks = [
                _create_chunk(
                    lines, file_path, start, end, name, kind
                )
            ]

        chunks.extend(region_chunks)
        covered_lines.update(range(start, end + 1))

    # Preserve imports, module-level statements, and other code
    # not included in a function or class.
    
    # Preserve imports, module-level statements, and other code
    # not included in a function or class.
    uncovered = [
        index for index in range(1, len(lines) + 1)
        if index not in covered_lines
        and lines[index - 1].strip()
    ]

    if uncovered:
        start = uncovered[0]
        previous = start

        for current in uncovered[1:]:
            gap = lines[previous:current - 1]

            # Merge nearby module-level statements separated
            # only by up to two blank lines.
            merge_region = (
                current - previous <= 3
                and all(not line.strip() for line in gap)
            )

            if not merge_region:
                chunks.extend(
                    _split_large_region(
                        lines,
                        file_path,
                        start,
                        previous,
                        chunk_size,
                        overlap,
                        "module",
                        "module",
                    )
                )
                start = current

            previous = current

        chunks.extend(
            _split_large_region(
                lines,
                file_path,
                start,
                previous,
                chunk_size,
                overlap,
                "module",
                "module",
            )
        )


    chunks.sort(key=lambda chunk: (chunk.start_line, chunk.end_line))
    return chunks
