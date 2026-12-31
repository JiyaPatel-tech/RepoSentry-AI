
import re

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.reposentry_models import GitCommit, GitCommitFile


STOP_WORDS = {
    "the", "and", "for", "with", "from", "this", "that",
    "what", "when", "where", "which", "who", "why",
    "how", "does", "did", "was", "were", "are", "is",
    "has", "have", "had", "can", "could", "would",
    "should", "into", "about", "their", "them", "its",
    "code", "repository", "repo", "please", "explain",
}


def extract_search_terms(query_text: str) -> list[str]:
    """Extract useful search terms from an investigation question."""

    if not query_text or not query_text.strip():
        raise ValueError("Search query cannot be empty.")

    words = re.findall(r"[a-zA-Z0-9_]+", query_text.lower())

    terms = [
        word for word in words
        if len(word) >= 3 and word not in STOP_WORDS
    ]

    return list(dict.fromkeys(terms))[:8]


def calculate_git_relevance(
    commit,
    changed_file,
    terms: list[str],
) -> float:
    """
    Calculate transparent keyword relevance for a Git commit.

    Higher scores indicate stronger keyword matches.
    """

    message = (commit.message or "").lower()
    author = (commit.author_name or "").lower()

    file_path = (
        (changed_file.file_path or "").lower()
        if changed_file else ""
    )

    diff = (
        (changed_file.diff or "").lower()
        if changed_file else ""
    )

    score = 0.0

    for term in terms:

        if term in message:
            score += 5.0

        if term in file_path:
            score += 4.0

        if term in diff:
            score += 2.0

        if term in author:
            score += 0.5

    return round(score, 4)


def retrieve_git_evidence(
    db: Session,
    query_text: str,
    repository_id: int,
    top_k: int = 5,
) -> list[dict]:
    """
    Retrieve and rank Git history evidence.

    Searches commit messages, author details, changed file paths,
    and stored code diffs.
    """

    if repository_id < 1:
        raise ValueError("Repository ID must be positive.")

    if top_k < 1:
        raise ValueError("top_k must be at least 1.")

    terms = extract_search_terms(query_text)

    if not terms:
        return []

    searchable_fields = [
        GitCommit.message,
        GitCommit.author_name,
        GitCommitFile.file_path,
        GitCommitFile.old_file_path,
        GitCommitFile.new_file_path,
        GitCommitFile.diff,
    ]

    conditions = []

    for term in terms:
        pattern = f"%{term}%"

        conditions.extend(
            field.ilike(pattern)
            for field in searchable_fields
        )

    results = (
        db.query(GitCommit, GitCommitFile)
        .outerjoin(
            GitCommitFile,
            GitCommitFile.commit_id == GitCommit.id,
        )
        .filter(
            GitCommit.repository_id == repository_id,
            or_(*conditions),
        )
        .all()
    )

    evidence = []

    for commit, changed_file in results:

        relevance_score = calculate_git_relevance(
            commit,
            changed_file,
            terms,
        )

        evidence.append({
            "evidence_type": "git_commit",
            "repository_id": commit.repository_id,
            "commit_hash": commit.commit_hash,
            "short_hash": commit.short_hash,
            "author_name": commit.author_name,
            "author_email": commit.author_email,
            "commit_message": commit.message,
            "committed_at": commit.committed_at.isoformat(),
            "file_path": (
                changed_file.file_path
                if changed_file else None
            ),
            "old_file_path": (
                changed_file.old_file_path
                if changed_file else None
            ),
            "new_file_path": (
                changed_file.new_file_path
                if changed_file else None
            ),
            "change_type": (
                changed_file.change_type
                if changed_file else None
            ),
            "diff": (
                changed_file.diff[:12000]
                if changed_file else ""
            ),
            "relevance_score": relevance_score,
        })

    # Sort by relevance first, then newest commit.
    evidence.sort(
        key=lambda item: (
            item["relevance_score"],
            item["committed_at"],
        ),
        reverse=True,
    )

    return evidence[:top_k]
