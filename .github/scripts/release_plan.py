"""Choose the next stable Towngas release from its manifest and GitHub releases."""

import json
import os
from pathlib import Path
import re
import subprocess

VERSION = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")


def release_tag(version, releases):
    """Return the tag to publish, or None when this version is already live."""
    desired = VERSION.fullmatch(version) if isinstance(version, str) else None
    if desired is None:
        raise ValueError("manifest version must be MAJOR.MINOR.PATCH")
    tag = f"v{version}"
    stable = []
    for release in releases:
        existing = release["tag_name"]
        if release["draft"] or release["prerelease"]:
            if existing == tag:
                raise ValueError(f"{tag} already belongs to a draft or prerelease")
            continue
        if existing == tag:
            return None
        if existing.startswith("v") and (match := VERSION.fullmatch(existing[1:])):
            stable.append(tuple(map(int, match.groups())))

    if stable and tuple(map(int, desired.groups())) <= max(stable):
        raise ValueError(f"{tag} must be newer than the latest published version")
    return tag


def main():
    manifest = json.loads(Path("custom_components/towngas/manifest.json").read_text(encoding="utf-8"))
    repository = os.environ["GITHUB_REPOSITORY"]
    pages = json.loads(subprocess.check_output([
        "gh", "api", "--paginate", "--slurp",
        f"repos/{repository}/releases?per_page=100",
    ], text=True, encoding="utf-8"))
    tag = release_tag(manifest["version"], (item for page in pages for item in page))
    print(f"Will test and publish {tag}." if tag else "Manifest version is already published; skipping.")
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
        print(f"tag={tag or ''}", file=output)


if __name__ == "__main__":
    main()
