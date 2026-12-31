
from sqlalchemy.orm import Session

from app.reposentry_models import Investigation, Repository


def create_investigation(
    db: Session,
    repository_id: int,
    user_id: int,
    question: str,
) -> dict:
    """
    Execute a LangGraph investigation and persist the final report.
    """

    if not question or not question.strip():
        raise ValueError("Investigation question cannot be empty.")

    normalized_question = question.strip().lower()
    casual_phrases = {
        "hi", "hello", "hey", "hii", "hiii", "yo", "sup",
        "good morning", "good afternoon", "good evening", "gm", "gn",
        "hi there", "hello there", "hey there",

        # Small talk / check-ins
        "how are you", "how r u", "whats up", "what is up", "wassup",
        "how is it going", "hows it going", "who are you", "what are you",
        "what can you do", "help", "help me",

        # Testing / timepass inputs
        "test", "testing", "test message", "test query", "just testing",
        "check", "check me", "check this", "ping", "pong", "timepass",
        "random", "asdf", "abc", "xyz", "nothing", "none", "idk",

        # Short acknowledgments / fillers
        "ok", "okay", "okk", "kk", "cool", "nice", "great", "good",
        "fine", "alright", "sure", "yes", "no", "nope", "yep", "yeah",
        "thanks", "thank you", "thx", "ty", "bye", "goodbye", "see ya",
        "please", "pls", "sorry", "hmm", "hm", "huh", "lol", "haha",
        }
    if normalized_question in casual_phrases or len(normalized_question.split()) < 2:
        raise ValueError(
        "Please ask a specific repository question (for example: "
        "\"How does authentication work?\" or \"Explain the pillow vulnerability GHSA-rr9w-vmjp-9cg9\")."
    )

    repository = (
        db.query(Repository)
        .filter(
            Repository.id == repository_id,
            Repository.owner_id == user_id,
        )
        .first()
    )

    if repository is None:
        raise ValueError("Repository not found or access denied.")

    investigation = Investigation(
        repository_id=repository_id,
        requested_by=user_id,
        question=question.strip(),
        status="pending",
    )

    db.add(investigation)
    db.commit()
    db.refresh(investigation)

    investigation_id = investigation.id

    try:
        investigation.status = "running"
        db.commit()

        from app.agents.investigation_graph import (
            create_investigation_graph,
        )

        graph = create_investigation_graph(db)

        initial_state = {
            "investigation_id": investigation_id,
            "repository_id": repository_id,
            "user_id": user_id,
            "question": question.strip(),
            "errors": [],
            "execution_trace": [],
        }

        result = graph.invoke(initial_state)

        evidence = result.get("combined_evidence", [])
        citations = result.get("citations", [])

        if not citations and evidence:
            citations = build_citations(evidence)

        answer = result.get("answer") or (
            "Insufficient evidence to generate a reliable "
            "investigation report. Please ingest the repository "
            "and ensure relevant evidence is available."
        )

        investigation = db.get(
            Investigation,
            investigation_id,
        )

        if investigation is None:
            raise RuntimeError("Investigation record disappeared.")

        investigation.answer = answer
        investigation.citations = citations
        investigation.evidence_count = len(evidence)
        investigation.execution_trace = result.get("execution_trace", [])
        investigation.verification_result = result.get(
            "verification_result", {}
        )
        investigation.claim_verification_result = result.get(
            "claim_verification_result", {}
        )
        investigation.status = "completed"

        db.commit()
        db.refresh(investigation)

        return {
            "id": investigation.id,
            "investigation_id": investigation.id,
            "repository_id": repository_id,
            "requested_by": user_id,
            "question": investigation.question,
            "status": investigation.status,
            "evidence_count": len(evidence),
            "evidence": evidence,
            "answer": investigation.answer,
            "citations": investigation.citations,
            "execution_trace": result.get("execution_trace", []),
            "verification_result": result.get(
                "verification_result", {}
            ),
            "claim_verification_result": result.get(
                "claim_verification_result", {}
            ),
        }

    except Exception:
        db.rollback()

        failed_investigation = db.get(
            Investigation,
            investigation_id,
        )

        if failed_investigation is not None:
            failed_investigation.status = "failed"
            db.commit()

        raise


def build_citations(evidence: list[dict]) -> list[dict]:
    """Build structured citations for code, Git and dependency evidence."""

    citations = []

    for index, item in enumerate(evidence, start=1):
        citation = {
            "citation_id": item.get("citation_id", f"E{index}"),
            "evidence_type": item.get("evidence_type", "code_chunk"),

            # Code evidence
            "file_path": item.get("file_path"),
            "start_line": item.get("start_line"),
            "end_line": item.get("end_line"),
            "chunk_id": item.get("chunk_id"),

            # Git evidence
            "commit_hash": item.get("commit_hash"),
            "short_hash": item.get("short_hash"),
            "commit_message": item.get("commit_message"),
            "change_type": item.get("change_type"),
            "old_file_path": item.get("old_file_path"),
            "new_file_path": item.get("new_file_path"),

            # Dependency security evidence
            "finding_id": item.get("finding_id"),
            "osv_id": item.get("osv_id"),
            "package": item.get("package"),
            "ecosystem": item.get("ecosystem"),
            "installed_version": item.get("installed_version"),
            "severity": item.get("severity"),
            "references": item.get("references", []),

            # Evidence excerpt
            "excerpt": (
                item.get("content")
                or item.get("diff")
                or item.get("description")
                or ""
            ),
        }

        citations.append(citation)

    return citations
