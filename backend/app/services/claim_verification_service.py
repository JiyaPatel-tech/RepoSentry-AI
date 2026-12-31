
import json
import re

from app.services.llm_service import get_gemini_client, GEMINI_MODEL


def verify_report_claims(
    question: str,
    answer: str,
    evidence: list[dict],
) -> dict:
    """Assess report claims against the supplied investigation evidence."""

    if not answer or not answer.strip():
        return {
            "status": "inconclusive",
            "claims": [],
            "total_claims": 0,
            "supported_count": 0,
            "unsupported_count": 0,
            "uncertain_count": 0,
            "issues": ["The report is empty."],
        }

    # Track evidence types independently of citation IDs.
    evidence_types = {
        item.get("evidence_type")
        for item in evidence
        if item.get("evidence_type")
    }
    allowed_scope_evidence_types = {
        "code_chunk",
        "git_commit",
        "dependency_finding",
    }

    evidence_map = {}

    for item in evidence:
        citation_id = item.get("citation_id")

        if not citation_id:
            continue

        evidence_map[citation_id] = {
            "evidence_type": item.get("evidence_type"),
            "file_path": item.get("file_path"),
            "start_line": item.get("start_line"),
            "end_line": item.get("end_line"),
            "content": item.get("content"),
            "commit_hash": item.get("commit_hash"),
            "commit_message": item.get("commit_message"),
            "diff": item.get("diff"),
            "osv_id": item.get("osv_id"),
            "package": item.get("package"),
            "installed_version": item.get("installed_version"),
            "severity": item.get("severity"),
            "description": item.get("description"),
        }

    if not evidence_map:
        return {
            "status": "inconclusive",
            "claims": [],
            "total_claims": 0,
            "supported_count": 0,
            "unsupported_count": 0,
            "uncertain_count": 0,
            "issues": ["No citation-linked evidence was available."],
        }

    prompt = f"""
You are a claim verification component for RepoSentry AI.

Your task is to assess factual claims in an investigation report
against the supplied evidence.

INVESTIGATION QUESTION:
{question}

REPORT:
{answer}

AVAILABLE EVIDENCE:
{json.dumps(evidence_map, indent=2, default=str)}

RULES:
1. Examine every important factual or technical claim.
2. Classify each claim as either:
   - repository_fact: A claim about the repository, its code,
     dependencies, security, or Git history.
   - evidence_scope: A claim about what evidence was or
     was not retrieved during this investigation.
3. Repository facts must be supported by directly relevant citations.
4. Evidence-scope claims must be checked against AVAILABLE EVIDENCE.
5. For evidence_scope claims, provide:
   - scope_evidence_type: MUST be exactly one of:
     "code_chunk", "git_commit", "dependency_finding".
   - Use "code_chunk" when discussing retrieved source code.
   - Never use labels such as "source_code", "dependency",
     or other names outside the allowed values.
   - scope_condition: Either "present" or "none_present".
6. Never mark a repository fact supported without citations.
7. Never assume a citation proves a claim merely because its ID exists.
8. Mark unsupported when evidence contradicts the claim or clearly
   fails to support it.
9. Mark uncertain when evidence is incomplete, ambiguous,
   or insufficient to decide.
10. Do not treat absence of vulnerability evidence as proof
    that software is secure.
11. Do not infer exploitability from a dependency manifest alone.
12. Do not invent citation IDs.
13. Treat each claim independently.
14. Do not rewrite the report.

Return ONLY valid JSON in this exact structure:
{{
  "claims": [
    {{
      "claim": "A concise claim from the report",
      "claim_type": "repository_fact",
      "scope_evidence_type": null,
      "scope_condition": null,
      "citation_ids": ["E1"],
      "verdict": "supported",
      "reason": "Explanation based on the evidence"
    }}
  ]
}}

Allowed claim_type values: repository_fact, evidence_scope.
Allowed verdicts: supported, unsupported, uncertain.
"""

    try:
        client = get_gemini_client()

        response = client.interactions.create(
            model=GEMINI_MODEL,
            input=prompt,
        )

        output = response.output_text

        if not output:
            raise ValueError("Empty verification response.")

        # Extract JSON if the model adds Markdown fences.
        match = re.search(r"\{.*\}", output, re.DOTALL)

        if not match:
            raise ValueError("No JSON object found.")

        parsed = json.loads(match.group())

        if not isinstance(parsed.get("claims"), list):
            raise ValueError("Invalid claims structure.")

        claims = []
        issues = []

        for claim in parsed["claims"]:
            if not isinstance(claim, dict):
                continue

            claim_type = claim.get("claim_type", "repository_fact")
            verdict = claim.get("verdict")
            reason = str(claim.get("reason", ""))

            citation_ids = claim.get("citation_ids", [])

            if not isinstance(citation_ids, list):
                citation_ids = []

            if verdict not in ("supported", "unsupported", "uncertain"):
                verdict = "uncertain"

            unknown_ids = [
                cid for cid in citation_ids
                if cid not in evidence_map
            ]

            if unknown_ids:
                issues.append(
                    f"Unknown citation IDs returned: {unknown_ids}"
                )

            if claim_type == "evidence_scope":
                # Scope claims are checked deterministically.
                scope_type = claim.get("scope_evidence_type")
                scope_condition = claim.get("scope_condition")

                if (
                    scope_type not in allowed_scope_evidence_types
                    or scope_condition not in ("present", "none_present")
                ):
                    verdict = "uncertain"
                    reason = (
                        "Invalid evidence-scope verification details."
                    )
                else:
                    actually_present = scope_type in evidence_types
                    expected_present = scope_condition == "present"

                    verdict = (
                        "supported"
                        if actually_present == expected_present
                        else "unsupported"
                    )

                    reason = (
                        f"Deterministic check: evidence type "
                        f"'{scope_type}' was "
                        f"{'found' if actually_present else 'not found'} "
                        f"in the retrieved evidence."
                    )

            elif claim_type == "repository_fact":
                # Repository facts require valid citations.
                if unknown_ids:
                    verdict = "uncertain"
                elif not citation_ids and verdict == "supported":
                    verdict = "unsupported"

            else:
                verdict = "uncertain"
                reason = "Unknown claim type."

            claims.append({
                "claim": str(claim.get("claim", "")),
                "claim_type": claim_type,
                "citation_ids": citation_ids,
                "verdict": verdict,
                "reason": reason,
            })

        supported = sum(
            c["verdict"] == "supported" for c in claims
        )
        unsupported = sum(
            c["verdict"] == "unsupported" for c in claims
        )
        uncertain = sum(
            c["verdict"] == "uncertain" for c in claims
        )

        return {
            "status": (
                "passed"
                if claims and unsupported == 0 and uncertain == 0
                else "review_required"
            ),
            "claims": claims,
            "total_claims": len(claims),
            "supported_count": supported,
            "unsupported_count": unsupported,
            "uncertain_count": uncertain,
            "issues": issues,
        }

    except Exception as exc:
        return {
            "status": "inconclusive",
            "claims": [],
            "total_claims": 0,
            "supported_count": 0,
            "unsupported_count": 0,
            "uncertain_count": 0,
            "issues": [
                f"Claim verification could not be completed: "
                f"{type(exc).__name__}"
            ],
        }
