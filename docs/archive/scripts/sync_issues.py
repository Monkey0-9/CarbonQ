"""Create the CarbonQ hardening issues on GitHub (requires `gh` auth).

Usage: python scripts/sync_issues.py [--dry-run]
Reads docs/issues/H*.md (title = first '# ' line, labels from `Labels:` line).
Skips creation when an open issue with the same title already exists.
"""
import os
import subprocess
import sys

ISSUE_DIR = os.path.join("docs", "issues")


def sh(*args):
    return subprocess.run(args, capture_output=True, text=True)


def main() -> None:
    dry = "--dry-run" in sys.argv
    files = sorted(f for f in os.listdir(ISSUE_DIR) if f.startswith("H") and f.endswith(".md"))
    for fname in files:
        body = open(os.path.join(ISSUE_DIR, fname)).read()
        title = next(line[2:].strip() for line in body.splitlines() if line.startswith("# "))
        labels = ""
        for line in body.splitlines():
            if line.lower().startswith("labels:"):
                labels = line.split(":", 1)[1].strip()
                break
        existing = sh("gh", "issue", "list", "--search", f'"{title}" in:title', "--json", "title")
        if title in existing.stdout:
            print(f"SKIP (exists): {title}")
            continue
        print(f"{'DRY-RUN ' if dry else ''}CREATE: {title} [{labels}]")
        if not dry:
            args = ["gh", "issue", "create", "--title", title, "--body-file",
                    os.path.join(ISSUE_DIR, fname)]
            if labels:
                args += ["--label", labels]
            r = sh(*args)
            print(r.stdout.strip() or r.stderr.strip())


if __name__ == "__main__":
    main()
