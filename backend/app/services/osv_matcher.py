
from packaging.version import InvalidVersion, Version
import semver


def compare_versions(first: str, second: str, ecosystem: str) -> int:
    """Return -1, 0, or 1 when first is lower, equal, or greater."""

    ecosystem = ecosystem.lower()

    if ecosystem == "pypi":
        a = Version(first)
        b = Version(second)

    elif ecosystem == "npm":
        a = semver.VersionInfo.parse(first.lstrip("v"))
        b = semver.VersionInfo.parse(second.lstrip("v"))

    else:
        raise ValueError(f"Unsupported ecosystem: {ecosystem}")

    return (a > b) - (a < b)


def version_in_range(version: str, events: list[dict], ecosystem: str) -> bool:
    """Check whether a version falls within an OSV event range."""

    if not isinstance(events, list):
        raise TypeError("OSV range events must be a list")

    introduced = None

    for event in events:
        if not isinstance(event, dict):
            raise TypeError("OSV range event must be a dictionary")

        if "introduced" in event:
            boundary = event["introduced"]

            if not isinstance(boundary, str) or not boundary:
                raise ValueError("Invalid introduced version")

            introduced = boundary
            continue

        boundary_key = next(
            (
                key
                for key in ("fixed", "last_affected", "limit")
                if key in event
            ),
            None,
        )

        if boundary_key is None:
            continue

        boundary = event[boundary_key]

        if not isinstance(boundary, str) or not boundary:
            raise ValueError("Invalid OSV range boundary")

        if introduced is not None:
            lower_ok = (
                introduced == "0"
                or compare_versions(version, introduced, ecosystem) >= 0
            )

            comparison = compare_versions(version, boundary, ecosystem)

            if boundary_key == "last_affected":
                upper_ok = comparison <= 0
            else:
                upper_ok = comparison < 0

            if lower_ok and upper_ok:
                return True

        introduced = None

    if introduced is not None:
        return (
            introduced == "0"
            or compare_versions(version, introduced, ecosystem) >= 0
        )

    return False

def is_version_affected(
    version: str,
    advisory: dict,
    ecosystem: str,
) -> bool:
    """Determine whether an installed version is affected by an OSV advisory."""

    if not version or not isinstance(advisory, dict):
        return False

    affected_entries = advisory.get("affected")

    if not isinstance(affected_entries, list):
        return False

    try:
        for affected in affected_entries:
            if not isinstance(affected, dict):
                continue

            package = affected.get("package")

            if not isinstance(package, dict):
                continue

            package_ecosystem = package.get("ecosystem")

            if not isinstance(package_ecosystem, str):
                continue

            if package_ecosystem.lower() != ecosystem.lower():
                continue

            versions = affected.get("versions", [])

            if isinstance(versions, list) and version in versions:
                return True

            ranges = affected.get("ranges", [])

            if not isinstance(ranges, list):
                continue

            for version_range in ranges:
                if not isinstance(version_range, dict):
                    continue

                range_type = version_range.get("type", "").upper()

                if range_type not in {"SEMVER", "ECOSYSTEM"}:
                    continue

                events = version_range.get("events", [])

                if not isinstance(events, list):
                    continue

                if version_in_range(version, events, ecosystem):
                    return True

    except (InvalidVersion, ValueError, TypeError, AttributeError):
        return False

    return False


def get_version_match_status(
    version: str,
    advisory: dict,
    ecosystem: str,
) -> str:
    """
    Return affected, not_affected, or unknown.

    Malformed or unsupported advisory data must never produce
    a definitive not_affected result.
    """
    if not version or not isinstance(advisory, dict):
        return "unknown"

    affected_entries = advisory.get("affected")

    if not isinstance(affected_entries, list) or not affected_entries:
        return "unknown"

    if not isinstance(ecosystem, str):
        return "unknown"

    ecosystem = ecosystem.lower()

    matching_package_found = False
    exact_versions_found = False
    supported_range_found = False
    unsupported_range_found = False
    malformed_data_found = False

    for affected in affected_entries:
        if not isinstance(affected, dict):
            malformed_data_found = True
            continue

        package = affected.get("package")

        if not isinstance(package, dict):
            malformed_data_found = True
            continue

        package_ecosystem = package.get("ecosystem")

        if not isinstance(package_ecosystem, str):
            malformed_data_found = True
            continue

        if package_ecosystem.lower() != ecosystem:
            continue

        matching_package_found = True

        versions = affected.get("versions", [])

        if not isinstance(versions, list):
            malformed_data_found = True
        else:
            exact_versions_found = True

            if version in versions:
                return "affected"

        ranges = affected.get("ranges", [])

        if not isinstance(ranges, list):
            malformed_data_found = True
            continue

        for version_range in ranges:
            if not isinstance(version_range, dict):
                malformed_data_found = True
                continue

            range_type = version_range.get("type")

            if not isinstance(range_type, str):
                malformed_data_found = True
                continue

            if range_type.upper() not in {"SEMVER", "ECOSYSTEM"}:
                unsupported_range_found = True
                continue

            events = version_range.get("events", [])

            if not isinstance(events, list):
                malformed_data_found = True
                continue

            supported_range_found = True

            try:
                if version_in_range(version, events, ecosystem):
                    return "affected"
            except (InvalidVersion, ValueError, TypeError, AttributeError):
                malformed_data_found = True

    if not matching_package_found:
        return "unknown"

    if malformed_data_found or unsupported_range_found:
        return "unknown"

    if not supported_range_found and not exact_versions_found:
        return "unknown"

    return "not_affected"

def get_version_match_confidence(
    version: str,
    advisory: dict,
    ecosystem: str,
) -> int | None:
    """
    Return an evidence-strength score for an affected version.

    100: Exact affected-version match.
     95: Supported OSV version-range match.
    None: No reliable affected-version match.
    """
    if not version or not isinstance(advisory, dict):
        return None

    affected_entries = advisory.get("affected")

    if not isinstance(affected_entries, list):
        return None

    if not isinstance(ecosystem, str):
        return None

    ecosystem = ecosystem.lower()
    range_match = False

    for affected in affected_entries:
        if not isinstance(affected, dict):
            continue

        package = affected.get("package")

        if not isinstance(package, dict):
            continue

        package_ecosystem = package.get("ecosystem")

        if not isinstance(package_ecosystem, str):
            continue

        if package_ecosystem.lower() != ecosystem:
            continue

        versions = affected.get("versions", [])

        if not isinstance(versions, list):
            continue

        if version in versions:
            return 100

        ranges = affected.get("ranges", [])

        if not isinstance(ranges, list):
            continue

        for version_range in ranges:
            if not isinstance(version_range, dict):
                continue

            range_type = version_range.get("type")

            if not isinstance(range_type, str):
                continue

            if range_type.upper() not in {"SEMVER", "ECOSYSTEM"}:
                continue

            events = version_range.get("events", [])

            if not isinstance(events, list):
                continue

            try:
                if version_in_range(version, events, ecosystem):
                    range_match = True
            except (InvalidVersion, ValueError, TypeError, AttributeError):
                continue

    return 95 if range_match else None