
import json
import re
import tomllib
from pathlib import Path

from packaging.requirements import InvalidRequirement, Requirement


SUPPORTED_MANIFESTS = {
    "requirements.txt",
    "pyproject.toml",
    "package.json",
    "package-lock.json",
    "poetry.lock",
    "uv.lock",
}


def parse_requirements_file(path: Path) -> list[dict]:
    dependencies = []

    for line in path.read_text(
        encoding="utf-8-sig"
    ).splitlines():

        line = line.strip()

        if not line or line.startswith("#") or line.startswith("-"):
            continue

        line = line.split(" #", 1)[0].strip()

        try:
            requirement = Requirement(line)
        except InvalidRequirement:
            continue

        dependencies.append({
            "name": requirement.name,
            "version_constraint": str(requirement.specifier) or None,
            "resolved_version": None,
            "ecosystem": "pypi",
            "manifest_file": path.name,
            "dependency_type": "direct",
        })

    return dependencies


def parse_pyproject_file(path: Path) -> list[dict]:
    with path.open("rb") as file:
        data = tomllib.load(file)

    project = data.get("project", {})
    dependencies = []

    for item in project.get("dependencies", []):
        try:
            requirement = Requirement(item)
        except InvalidRequirement:
            continue

        dependencies.append({
            "name": requirement.name,
            "version_constraint": str(requirement.specifier) or None,
            "resolved_version": None,
            "ecosystem": "pypi",
            "manifest_file": path.name,
            "dependency_type": "direct",
        })

    optional = project.get("optional-dependencies", {})

    for group, items in optional.items():
        for item in items:
            try:
                requirement = Requirement(item)
            except InvalidRequirement:
                continue

            dependencies.append({
                "name": requirement.name,
                "version_constraint": str(requirement.specifier) or None,
                "resolved_version": None,
                "ecosystem": "pypi",
                "manifest_file": path.name,
                "dependency_type": f"optional:{group}",
            })

    return dependencies


def parse_python_lock_file(path: Path) -> list[dict]:
    """Parse Poetry and uv lockfiles."""

    with path.open("rb") as file:
        data = tomllib.load(file)

    dependencies = []

    for package in data.get("package", []):
        name = package.get("name")
        version = package.get("version")

        if not name or not version:
            continue

        dependencies.append({
            "name": name,
            "version_constraint": None,
            "resolved_version": version,
            "ecosystem": "pypi",
            "manifest_file": path.name,
            "dependency_type": "locked",
        })

    return dependencies



def parse_package_json(path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    dependencies = []

    for section, dependency_type in (
        ("dependencies", "production"),
        ("devDependencies", "development"),
        ("optionalDependencies", "optional"),
        ("peerDependencies", "peer"),
    ):
        for name, version in data.get(section, {}).items():
            dependencies.append({
                "name": name,
                "version_constraint": str(version),
                "resolved_version": None,
                "ecosystem": "npm",
                "manifest_file": path.name,
                "dependency_type": dependency_type,
            })

    return dependencies


def parse_package_lock(path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    dependencies = []
    packages = data.get("packages", {})

    # npm lockfile versions 2 and 3.
    if packages:
        for package_path, details in packages.items():
            if not package_path.startswith("node_modules/"):
                continue

            name = package_path.split("node_modules/")[-1]

            dependencies.append({
                "name": name,
                "version_constraint": None,
                "resolved_version": details.get("version"),
                "ecosystem": "npm",
                "manifest_file": path.name,
                "dependency_type": (
                    "development"
                    if details.get("dev")
                    else "production"
                ),
            })

    # npm lockfile version 1.
    else:
        def collect_legacy(items):
            for name, details in items.items():
                dependencies.append({
                    "name": name,
                    "version_constraint": None,
                    "resolved_version": details.get("version"),
                    "ecosystem": "npm",
                    "manifest_file": path.name,
                    "dependency_type": "direct",
                })
                collect_legacy(details.get("dependencies", {}))

        collect_legacy(data.get("dependencies", {}))

    return dependencies


def discover_manifests(repository_path: str) -> list[Path]:
    root = Path(repository_path).resolve()

    if not root.exists() or not root.is_dir():
        raise ValueError("Repository path does not exist.")

    ignored_directories = {
        ".git",
        "node_modules",
        "venv",
        ".venv",
        "__pycache__",
        "dist",
        "build",
    }

    manifests = []

    for current, directories, files in __import__("os").walk(root):
        directories[:] = [
            directory
            for directory in directories
            if directory not in ignored_directories
        ]

        for filename in files:
            if filename in SUPPORTED_MANIFESTS:
                manifests.append(Path(current) / filename)

    return manifests


def parse_dependency_manifests(repository_path: str) -> list[dict]:
    root = Path(repository_path).resolve()
    manifests = discover_manifests(str(root))

    results = []

    for manifest in manifests:
        if manifest.name == "requirements.txt":
            dependencies = parse_requirements_file(manifest)

        elif manifest.name == "pyproject.toml":
            dependencies = parse_pyproject_file(manifest)

        elif manifest.name == "package.json":
            dependencies = parse_package_json(manifest)

        elif manifest.name == "package-lock.json":
            dependencies = parse_package_lock(manifest)

        elif manifest.name in {"poetry.lock", "uv.lock"}:
            dependencies = parse_python_lock_file(manifest)

        else:
            continue

        for dependency in dependencies:
            dependency["manifest_path"] = str(
                manifest.relative_to(root)
            )

        results.extend(dependencies)

    return results
