
import json
from collections import defaultdict

from sqlalchemy.orm import Session

from app.reposentry_models import RepositoryDependency, SecurityFinding
from app.services.osv_client import query_osv_batch, fetch_osv_advisory
from app.services.osv_matcher import (
    get_version_match_status,
    get_version_match_confidence,
)
from cvss import CVSS3, CVSS4


def normalize_severity(advisory: dict) -> str:
    """Normalize severity using the highest available CVSS score."""

    severity_rank = {
        "unknown": 0,
        "low": 1,
        "medium": 2,
        "high": 3,
        "critical": 4,
    }

    cvss_severities = []

    severity_entries = advisory.get("severity", [])

    for entry in severity_entries:
        score = entry.get("score")

        if not isinstance(score, str):
            continue

        # Process CVSS vector strings.
        try:
            if score.startswith("CVSS:4.0/"):
                parsed = CVSS4(score)
            elif score.startswith(("CVSS:3.0/", "CVSS:3.1/")):
                parsed = CVSS3(score)
            else:
                parsed = None

            if parsed:
                severity = parsed.severities()[0].lower()

                if severity in severity_rank and severity != "unknown":
                    cvss_severities.append(severity)
                    continue

        except (ValueError, TypeError):
            pass

        # Process numeric CVSS scores.
        try:
            numeric_score = float(score)
        except (TypeError, ValueError):
            continue

        if not 0 <= numeric_score <= 10:
            continue

        if numeric_score >= 9.0:
            cvss_severities.append("critical")
        elif numeric_score >= 7.0:
            cvss_severities.append("high")
        elif numeric_score >= 4.0:
            cvss_severities.append("medium")
        else:
            cvss_severities.append("low")

    # Always select the highest available CVSS severity.
    if cvss_severities:
        return max(cvss_severities, key=severity_rank.get)

    # Fall back to OSV severity labels.
    for section in ("database_specific", "ecosystem_specific"):
        severity = advisory.get(section, {}).get("severity")

        if isinstance(severity, str):
            normalized = severity.lower()

            if normalized in severity_rank and normalized != "unknown":
                return normalized

    return "unknown"


def scan_repository_dependencies(
    db: Session,
    repository_id: int,
) -> dict:
    """Scan resolved repository dependencies against OSV advisories."""

    dependencies = (
        db.query(RepositoryDependency)
        .filter(
            RepositoryDependency.repository_id == repository_id,
            RepositoryDependency.resolved_version.isnot(None),
        )
        .all()
    )

    # Deduplicate API queries while retaining every manifest occurrence.
    dependency_groups = defaultdict(list)

    for dependency in dependencies:
        key = (
            dependency.ecosystem.lower(),
            dependency.name.lower(),
            dependency.resolved_version,
        )
        dependency_groups[key].append(dependency)

    query_dependencies = [
        {
            "name": group[0].name,
            "ecosystem": group[0].ecosystem,
            "resolved_version": group[0].resolved_version,
        }
        for group in dependency_groups.values()
    ]

    if not query_dependencies:
        return {
            "dependencies_scanned": 0,
            "advisories_checked": 0,
            "findings_created": 0,
            "findings_updated": 0,
            "unknown_matches": 0,
        }

    created = 0
    updated = 0
    advisories_checked = 0
    unknown_matches = 0

    try:
        results = query_osv_batch(query_dependencies)

        for (
            (ecosystem, package_name, version),
            dependencies_for_package,
        ), result in zip(dependency_groups.items(), results):

            for vulnerability in result.get("vulns", []):
                vulnerability_id = vulnerability.get("id")

                if not vulnerability_id:
                    continue

                advisory = fetch_osv_advisory(vulnerability_id)
                advisories_checked += 1

                match_status = get_version_match_status(
                    version,
                    advisory,
                    ecosystem,
                )

                if match_status == "unknown":
                    unknown_matches += 1
                    continue

                if match_status == "not_affected":
                    continue

                # Verify the advisory actually refers to this package.
                matching_package = any(
                    item.get("package", {}).get("name", "").lower()
                    == package_name
                    and item.get("package", {}).get("ecosystem", "").lower()
                    == ecosystem
                    for item in advisory.get("affected", [])
                )

                if not matching_package:
                    continue

                severity = normalize_severity(advisory)
                confidence_score = get_version_match_confidence(
                    version,
                    advisory,
                    ecosystem,
                )
                title = f"[OSV] {package_name} - {vulnerability_id}"

                references = [
                    item.get("url")
                    for item in advisory.get("references", [])
                    if item.get("url")
                ]

                evidence = json.dumps(
                    {
                        "source": "OSV",
                        "osv_id": vulnerability_id,
                        "package": package_name,
                        "ecosystem": ecosystem,
                        "installed_version": version,
                        "affected": advisory.get("affected", []),
                        "references": references,
                        "confidence_score": confidence_score,
                    }
                )

                # Avoid processing the same manifest more than once
                # for this package and advisory.
                processed_manifest_paths = set()

                for dependency in dependencies_for_package:
                    manifest_path = dependency.manifest_path

                    if manifest_path in processed_manifest_paths:
                        continue

                    processed_manifest_paths.add(manifest_path)

                    finding = (
                        db.query(SecurityFinding)
                        .filter(
                            SecurityFinding.repository_id == repository_id,
                            SecurityFinding.category == "dependency_vulnerability",
                            SecurityFinding.title == title,
                            SecurityFinding.file_path == manifest_path,
                        )
                        .first()
                    )

                    description = (
                        advisory.get("details")
                        or advisory.get("summary")
                        or "The installed dependency version is affected by a known OSV advisory."
                    )

                    if finding:
                        finding.description = description
                        finding.severity = severity
                        finding.evidence = evidence
                        updated += 1

                    else:
                        finding = SecurityFinding(
                            repository_id=repository_id,
                            title=title,
                            description=description,
                            severity=severity,
                            category="dependency_vulnerability",
                            file_path=manifest_path,
                            evidence=evidence,
                            status="open",
                        )

                        db.add(finding)
                        created += 1

        db.commit()

    except Exception:
        db.rollback()
        raise

    return {
        "dependencies_scanned": len(dependencies),
        "advisories_checked": advisories_checked,
        "findings_created": created,
        "findings_updated": updated,
        "unknown_matches": unknown_matches,
    }
