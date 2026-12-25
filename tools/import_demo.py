#!/usr/bin/env python3
"""Copy a finished Game Kit game (a demo) into this new game folder.

Keeps this folder's kit files (rules, skills, release pipeline, export presets), so the
copy never keeps the author's app ID. Points player links at the new repo.

  python3 tools/import_demo.py <demo-folder> --owner <github-user> --repo <repo-name>
"""

from __future__ import annotations

import argparse
from pathlib import Path
import re
import shutil

ROOT = Path(__file__).resolve().parent.parent
# These stay from starter/. export_presets.cfg holds the Android app ID.
KEEP = {
    ".git", ".github", ".claude", ".gitignore", ".godot",
    "AGENTS.md", "CLAUDE.md", "SKILLS.md", "export_presets.cfg",
}
SECRET = re.compile(r"(^keys\.cfg$|\.keystore$|\.jks$|\.b64$|^\.env$|^export_credentials\.cfg$)")


def demo_links(demo: Path) -> tuple[str, str] | None:
    """The author's (owner, repo), read from the links in the demo's README."""
    readme = demo / "README.md"
    if not readme.exists():
        return None
    m = re.search(r"https://github\.com/([\w-]+)/([\w.-]+?)/(?:releases|issues)", readme.read_text(encoding="utf-8"))
    return (m.group(1), m.group(2)) if m else None


def main() -> int:
    p = argparse.ArgumentParser(description="Copy a finished Game Kit game into this folder.")
    p.add_argument("demo", help="Folder with the downloaded demo.")
    p.add_argument("--owner", required=True, help="Your GitHub username.")
    p.add_argument("--repo", required=True, help="Your new repo name.")
    p.add_argument("--force", action="store_true", help="Replace a game that is already here.")
    args = p.parse_args()

    demo = Path(args.demo).expanduser().resolve()
    if not (demo / "project.godot").exists():
        raise SystemExit(f"ERROR: no project.godot in {demo}")
    if demo == ROOT or ROOT in demo.parents or demo in ROOT.parents:
        raise SystemExit("ERROR: keep the demo folder outside this game folder.")
    if (ROOT / "DESIGN.md").exists() and not args.force:
        raise SystemExit("ERROR: this folder already has a game (DESIGN.md). Use an empty one, or pass --force.")

    count = 0
    for src in sorted(demo.rglob("*")):
        rel = src.relative_to(demo)
        if rel.parts[0] in KEEP or src.is_symlink() or not src.is_file():
            continue
        # The kit's own newer tools win over the demo's older copies.
        if SECRET.search(src.name) or rel.as_posix() in ("tools/setup_release.py", "tools/import_demo.py"):
            continue
        dst = ROOT / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        count += 1
    print(f"OK: copied {count} files (kept this folder's kit files)")

    author = demo_links(demo)
    if not author:
        print("WARN: no author links found in README.md. Check the player links by hand.")
        return 0
    owner, repo = author
    for name in ("README.md", "FAQ.md"):
        f = ROOT / name
        if f.exists():
            txt = f.read_text(encoding="utf-8")
            txt = txt.replace(f"github.com/{owner}/{repo}", f"github.com/{args.owner}/{args.repo}")
            txt = txt.replace(f"{owner}.github.io/{repo}", f"{args.owner}.github.io/{args.repo}")
            f.write_text(txt, encoding="utf-8")
    credits = ROOT / "CREDITS.md"
    line = f"Based on https://github.com/{owner}/{repo} by {owner}."
    old = credits.read_text(encoding="utf-8") if credits.exists() else "# Credits\n"
    if line not in old:
        credits.write_text(old.rstrip("\n") + f"\n\n## Original\n{line}\n", encoding="utf-8")
    print(f"OK: links now point to {args.owner}/{args.repo}; credit for {owner} is in CREDITS.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
