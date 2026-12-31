
from sqlalchemy.orm import Session

from app.agents.investigation_state import InvestigationState
from app.services.evidence_retriever import retrieve_evidence


MAX_RETRIEVAL_QUERIES = 8
EVIDENCE_PER_QUERY = 10


def build_retrieval_queries(question: str) -> list[str]:
    """Build focused retrieval queries from an investigation question."""

    normalized_question = " ".join(question.split())

    if not normalized_question:
        return []

    queries = [normalized_question]

    investigation_stages = {
        "image acquisition": [
            "image acquisition download collection image dataset",
            "collect download crawl fetch source images",
        ],
        "preprocessing": [
            "image preprocessing resize normalize transform validation",
        ],
        "grounding dino": [
            "Grounding DINO object detection text prompts bounding boxes",
        ],
        "sam segmentation": [
            "Segment Anything Model SAM generate segmentation masks",
            "SAM mask generation image segmentation predictor",
        ],
        "invalid detection filtering": [
            "filter invalid detections confidence threshold bounding box validation",
            "intersection over union IoU duplicate suppression calculate_box_iou",
        ],
        "coco annotation": [
            "convert segmentation masks into COCO polygon annotations",
            "COCO annotation categories segmentation polygons save JSON",
        ],
    }

    question_lower = normalized_question.lower()

    for stage, focused_queries in investigation_stages.items():
        stage_keywords = stage.split()

        if any(keyword in question_lower for keyword in stage_keywords):
            queries.extend(focused_queries)

    # Preserve order while removing duplicate queries.
    unique_queries = list(dict.fromkeys(queries))

    return unique_queries[:MAX_RETRIEVAL_QUERIES]


def merge_retrieved_evidence(
    evidence_batches: list[tuple[str, list[dict]]],
) -> list[dict]:
    """Merge evidence from multiple queries without duplicate chunks."""

    merged = {}

    for query, evidence_items in evidence_batches:
        for item in evidence_items:
            if item.get("evidence_type") != "code_chunk":
                continue

            chunk_id = item.get("chunk_id")

            if chunk_id is None:
                continue

            if chunk_id not in merged:
                merged_item = dict(item)
                merged_item["matched_queries"] = [query]
                merged_item["query_match_count"] = 1
                merged[chunk_id] = merged_item
            else:
                existing = merged[chunk_id]

                if query not in existing["matched_queries"]:
                    existing["matched_queries"].append(query)
                    existing["query_match_count"] += 1

                existing["rrf_score"] = (
                    existing.get("rrf_score", 0.0)
                    + item.get("rrf_score", 0.0)
                )

                sources = existing.setdefault("retrieval_sources", [])

                for source in item.get("retrieval_sources", []):
                    if source not in sources:
                        sources.append(source)

    return list(merged.values())


def create_code_retrieval_agent(db: Session):
    """Create a multi-query code retrieval node."""

    def code_retrieval_agent(state: InvestigationState) -> dict:
        repository_id = state.get("repository_id")
        question = state.get("question", "")

        if not repository_id:
            return {
                "code_evidence": [],
                "errors": state.get("errors", [])
                + ["Code retrieval skipped: repository_id is missing."],
                "execution_trace": state.get("execution_trace", [])
                + ["code_retrieval_agent"],
            }

        retrieval_queries = build_retrieval_queries(question)

        if not retrieval_queries:
            return {
                "code_evidence": [],
                "errors": state.get("errors", [])
                + ["Code retrieval skipped: investigation question is empty."],
                "execution_trace": state.get("execution_trace", [])
                + ["code_retrieval_agent"],
            }

        evidence_batches = []

        for query in retrieval_queries:
            evidence = retrieve_evidence(
                db=db,
                query_text=query,
                repository_id=repository_id,
                top_k=EVIDENCE_PER_QUERY,
                index_version=None,
            )

            evidence_batches.append((query, evidence))

        code_evidence = merge_retrieved_evidence(evidence_batches)

        return {
            "code_evidence": code_evidence,
            "execution_trace": state.get("execution_trace", [])
            + ["code_retrieval_agent"],
        }

    return code_retrieval_agent
