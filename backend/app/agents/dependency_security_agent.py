import json

from sqlalchemy.orm import Session

from app.agents.investigation_state import InvestigationState
from app.reposentry_models import SecurityFinding
from app.services.osv_scan_service import scan_repository_dependencies


def create_dependency_security_agent(db: Session):
    """Retrieve individual OSV findings for an investigation."""

    def dependency_security_agent(state: InvestigationState) -> dict:
        repository_id = state.get("repository_id")

        if not repository_id:
            return {
                "dependency_evidence": [],
                "errors": state.get("errors", [])
                + ["Dependency scan skipped: repository_id is missing."],
                "execution_trace": state.get("execution_trace", [])
                + ["dependency_security_agent"],
            }

        scan_result = scan_repository_dependencies(
            db=db,
            repository_id=repository_id,
        )

        findings = (
            db.query(SecurityFinding)
            .filter(
                SecurityFinding.repository_id == repository_id,
                SecurityFinding.category == "dependency_vulnerability",
                SecurityFinding.status == "open",
            )
            .all()
        )

        dependency_evidence = []

        for finding in findings:
            try:
                details = json.loads(finding.evidence)
            except (TypeError, json.JSONDecodeError):
                continue

            if not all(
                details.get(key)
                for key in ("osv_id", "package", "installed_version")
            ):
                continue

            dependency_evidence.append({
                "evidence_type": "dependency_finding",
                "finding_id": finding.id,
                "osv_id": details["osv_id"],
                "package": details["package"],
                "ecosystem": details.get("ecosystem"),
                "installed_version": details["installed_version"],
                "title": finding.title,
                "description": finding.description,
                "severity": finding.severity,
                "file_path": finding.file_path,
                "references": details.get("references", []),
                "status": finding.status,
            })

        return {
            "dependency_evidence": dependency_evidence,
            "execution_trace": state.get("execution_trace", [])
            + ["dependency_security_agent"],
        }

    return dependency_security_agent