from sqlalchemy import select
from sqlalchemy.orm import Session

from app.reposentry_models import RepositoryDependency


def save_repository_dependencies(
    db: Session,
    repository_id: int,
    dependencies: list[dict],
) -> dict:
    inserted = 0
    updated = 0

    # Deduplicate in memory by unique key so the same batch never double-inserts
    deduped: dict[tuple[str, str, str], dict] = {}
    for dependency in dependencies:
        key = (
            dependency["ecosystem"],
            dependency["name"],
            dependency["manifest_path"],
        )
        deduped[key] = dependency

    try:
        for dependency in deduped.values():
            statement = select(RepositoryDependency).where(
                RepositoryDependency.repository_id == repository_id,
                RepositoryDependency.ecosystem == dependency["ecosystem"],
                RepositoryDependency.name == dependency["name"],
                RepositoryDependency.manifest_path == dependency["manifest_path"],
            )

            existing = db.scalar(statement)

            if existing:
                existing.version_constraint = dependency.get(
                    "version_constraint"
                )
                existing.resolved_version = dependency.get(
                    "resolved_version"
                )
                existing.dependency_type = dependency.get(
                    "dependency_type", "runtime"
                )
                updated += 1
            else:
                db.add(
                    RepositoryDependency(
                        repository_id=repository_id,
                        name=dependency["name"],
                        ecosystem=dependency["ecosystem"],
                        version_constraint=dependency.get(
                            "version_constraint"
                        ),
                        resolved_version=dependency.get(
                            "resolved_version"
                        ),
                        manifest_path=dependency["manifest_path"],
                        dependency_type=dependency.get(
                            "dependency_type", "runtime"
                        ),
                    )
                )
                inserted += 1

        db.flush()

        return {
            "dependencies_found": len(deduped),
            "dependencies_inserted": inserted,
            "dependencies_updated": updated,
        }

    except Exception:
        db.rollback()
        raise