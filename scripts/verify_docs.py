"""Check local Markdown file links without network access or optional dependencies.

Checks inline links/images and reference definitions in top-level, docs/ and web/
Markdown files. Fenced examples, external URLs and fragment-only links are ignored.
This checks file destinations, not remote availability or heading fragments.
"""

import argparse
import re
from collections.abc import Iterator
from pathlib import Path
from urllib.parse import unquote, urlsplit

_INLINE = re.compile(r"!?\[[^\]\n]*\]\(\s*(?:<([^>\n]+)>|([^\s)]+))")
_REFERENCE = re.compile(r"^\s{0,3}\[[^\]\n]+\]:\s*(?:<([^>\n]+)>|(\S+))")
_FENCE = re.compile(r"^\s{0,3}(`{3,}|~{3,})")


def destinations(path: Path) -> Iterator[tuple[int, str]]:
    """Yield local-link candidates outside fenced code, with source line numbers."""
    fence = ""
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        marker = _FENCE.match(line)
        if marker:
            token = marker.group(1)
            if not fence:
                fence = token
            elif (
                token[0] == fence[0]
                and len(token) >= len(fence)
                and not line.strip()[len(token) :].strip()
            ):
                fence = ""
            continue
        if fence:
            continue
        reference = _REFERENCE.match(line)
        matches = [reference] if reference else _INLINE.finditer(line)
        for match in matches:
            yield number, match.group(1) or match.group(2)


def check_links(root: Path) -> list[str]:
    """Return stable diagnostics for missing local file destinations."""
    paths = sorted(
        {*root.glob("*.md"), *(root / "docs").rglob("*.md"), *(root / "web").glob("*.md")}
    )
    errors = []
    for path in paths:
        for number, target in destinations(path):
            url = urlsplit(target)
            if url.scheme or url.netloc or not url.path:
                continue
            destination = (root if url.path.startswith("/") else path.parent) / unquote(
                url.path
            ).lstrip("/")
            if not destination.exists():
                errors.append(f"{path.relative_to(root)}:{number}: missing destination {target}")
    return errors


def main() -> int:
    """Check documentation links and return a nonzero exit status on failure."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    root = args.root.resolve()
    if not (root / "README.md").is_file():
        parser.error("--root must contain README.md")
    errors = check_links(root)
    if errors:
        print("\n".join(errors))
        return 1
    print("Documentation local file links passed (remote URLs and heading fragments not checked).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
