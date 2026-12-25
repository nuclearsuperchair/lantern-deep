#!/usr/bin/env python3
"""Automatic, secret-safe release setup for Game Kit repos.

Configures GitHub repo, GitHub Pages + v* tag rule, release.yml, export_presets.cfg,
Android signing secrets, GD-Sync secrets, and optional itch.io butler secrets via `gh`.
Never prints any secret value to stdout or stderr, and rejects fake/placeholder keys.
"""

from __future__ import annotations

import argparse
import base64
import configparser
import getpass
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
import webbrowser


ROOT = Path(__file__).resolve().parent.parent
RELEASE_YML = ROOT / ".github" / "workflows" / "release.yml"
EXPORT_PRESETS = ROOT / "export_presets.cfg"
PROJECT_GODOT = ROOT / "project.godot"
GDSYNC_KEYS_CFG = ROOT / "addons" / "GD-Sync" / "keys.cfg"
PLACEHOLDER_GAME = "my-game"
PLACEHOLDER_PKG = "com.nicknamegames.mygame"
PLACEHOLDER_TITLE = "My Game"

FAKE_WORDS = (
    "fake",
    "dummy",
    "placeholder",
    "example",
    "changeme",
    "replace",
    "your_key",
    "your-key",
    "insert",
    "sample",
    "notareal",
    "not-a-real",
    "testkey",
    "test_key",
    "test-key",
    "todo",
    "xxxx",
    "12345678",
)


def run(cmd: list[str], *, input_text: str | None = None, check: bool = False) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        cwd=str(ROOT),
        input=input_text,
        text=True,
        capture_output=True,
        check=check,
    )


def which(name: str) -> str | None:
    return shutil.which(name)


def validate_real_key(name: str, value: str, *, min_len: int = 16) -> None:
    v = value.strip()
    if len(v) < min_len:
        raise SystemExit(
            f"ERROR: {name} looks too short (under {min_len} chars). "
            "STOP: never use fake or placeholder keys. Have the user get the real key from the website."
        )
    if any(ch.isspace() for ch in v):
        raise SystemExit(
            f"ERROR: {name} contains spaces or newlines. Copy only the real key value."
        )
    low = v.lower()
    if any(word in low for word in FAKE_WORDS) or len(set(low)) < 5:
        raise SystemExit(
            f"ERROR: {name} looks like a fake or placeholder value. "
            "STOP: never invent keys. Ask the user to paste their real key."
        )


def verify_itch_api_key(api_key: str) -> str:
    """Verify the itch.io API key live against api.itch.io/profile without printing the key."""
    req = urllib.request.Request(
        "https://api.itch.io/profile",
        headers={"Authorization": api_key, "User-Agent": "game-kit-setup"},
    )
    try:
        with urllib.request.urlopen(req, timeout=12) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
            user = (data.get("user") or {}).get("username") or ""
            if resp.status == 200 and user:
                return user
            raise SystemExit("ERROR: itch.io rejected that API key. Create a real key at https://itch.io/user/settings/api-keys.")
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            raise SystemExit(
                "ERROR: itch.io rejected that API key (invalid key). "
                "Never use fake keys — create a real key at https://itch.io/user/settings/api-keys."
            )
        raise SystemExit(f"ERROR: could not verify itch.io API key (HTTP {e.code}).")
    except urllib.error.URLError as e:
        raise SystemExit(f"ERROR: network error while verifying itch.io API key: {e.reason}")


def validate_keystore_bytes(ks_bytes: bytes, *, ks_path: Path | None = None, password: str | None = None) -> None:
    if len(ks_bytes) < 200:
        raise SystemExit("ERROR: keystore file is too small to be a real Android keystore.")
    # JKS starts with 0xFEEDFEED; PKCS12 starts with ASN.1 sequence 0x30
    if not (ks_bytes[:4] == b"\xfe\xed\xfe\xed" or ks_bytes[:1] == b"\x30"):
        raise SystemExit("ERROR: file does not look like a valid JKS or PKCS12 Android keystore.")
    if ks_path and password and which("keytool"):
        res = run(["keytool", "-list", "-keystore", str(ks_path), "-storepass", password])
        if res.returncode != 0:
            raise SystemExit("ERROR: keytool could not open that keystore with the given password.")


def gui_prompt_fields(
    title: str,
    intro: str,
    fields: list[tuple[str, bool]],
    *,
    help_url: str | None = None,
) -> dict[str, str] | None:
    """Open a simple native desktop dialog so a kid can paste real keys without using chat or a terminal."""
    try:
        import tkinter as tk
    except Exception:
        return None

    try:
        root = tk.Tk()
    except Exception:
        return None

    root.title(title)
    root.resizable(False, False)
    result: dict[str, str] | None = None

    frame = tk.Frame(root, padx=16, pady=14)
    frame.pack(fill="both", expand=True)

    tk.Label(frame, text=intro, justify="left", wraplength=440).pack(anchor="w", pady=(0, 10))

    if help_url:
        btn_row = tk.Frame(frame)
        btn_row.pack(anchor="w", pady=(0, 10))
        tk.Button(
            btn_row,
            text=f"Open {help_url}",
            command=lambda: webbrowser.open(help_url),
        ).pack(side="left")

    entries: dict[str, tk.Entry] = {}
    for label, secret in fields:
        tk.Label(frame, text=label).pack(anchor="w", pady=(4, 2))
        ent = tk.Entry(frame, width=54, show="*" if secret else "")
        ent.pack(fill="x", pady=(0, 4))
        entries[label] = ent

    if fields:
        entries[fields[0][0]].focus_set()

    def on_ok() -> None:
        nonlocal result
        result = {label: ent.get().strip() for label, ent in entries.items()}
        root.destroy()

    def on_cancel() -> None:
        nonlocal result
        result = None
        root.destroy()

    actions = tk.Frame(frame)
    actions.pack(fill="x", pady=(10, 0))
    tk.Button(actions, text="Cancel", command=on_cancel, width=10).pack(side="right", padx=(6, 0))
    tk.Button(actions, text="Save to GitHub", command=on_ok, width=14).pack(side="right")

    root.bind("<Return>", lambda _e: on_ok())
    root.bind("<Escape>", lambda _e: on_cancel())
    root.lift()
    root.attributes("-topmost", True)
    root.after(200, lambda: root.attributes("-topmost", False))
    root.mainloop()
    return result


def require_tty_or_abort(what: str, alternative: str) -> None:
    if not sys.stdin.isatty():
        raise SystemExit(
            f"ERROR: cannot prompt for {what} because stdin is not a real terminal. "
            f"STOP — do NOT pipe fake values. {alternative}"
        )


def gh_user() -> str | None:
    if not which("gh"):
        return None
    res = run(["gh", "api", "user", "-q", ".login"])
    if res.returncode == 0 and res.stdout.strip():
        return res.stdout.strip()
    return None


def git_origin() -> str | None:
    res = run(["git", "remote", "get-url", "origin"])
    if res.returncode == 0 and res.stdout.strip():
        return res.stdout.strip()
    return None


def parse_github_repo(url: str | None) -> tuple[str, str] | None:
    if not url:
        return None
    m = re.search(r"github\.com[:/]([^/\s]+)/([^/\s]+?)(?:\.git)?$", url.strip())
    if not m:
        return None
    return m.group(1), m.group(2)


def read_release_env() -> dict[str, str]:
    out: dict[str, str] = {}
    if not RELEASE_YML.exists():
        return out
    for line in RELEASE_YML.read_text(encoding="utf-8").splitlines():
        for key in ("GODOT_VERSION", "GAME", "ITCH_TARGET"):
            m = re.match(rf"^\s*{key}:\s*(.+?)\s*(?:#.*)?$", line)
            if m:
                out[key] = m.group(1).strip().strip('"').strip("'")
    return out


def read_export_meta() -> dict[str, str]:
    out: dict[str, str] = {}
    if not EXPORT_PRESETS.exists():
        return out
    for line in EXPORT_PRESETS.read_text(encoding="utf-8").splitlines():
        for key in ("package/unique_name", "package/name"):
            m = re.match(rf'^{re.escape(key)}="(.*)"\s*$', line.strip())
            if m:
                out[key] = m.group(1)
    return out


def check_gdsync_project() -> dict[str, bool]:
    has_dir = (ROOT / "addons" / "GD-Sync").is_dir()
    has_autoload = False
    has_plugin = False
    if PROJECT_GODOT.exists():
        txt = PROJECT_GODOT.read_text(encoding="utf-8")
        has_autoload = bool(re.search(r"^\s*GDSync\s*=", txt, re.M))
        has_plugin = "res://addons/GD-Sync/plugin.cfg" in txt
    return {
        "installed": has_dir,
        "autoload": has_autoload,
        "editor_plugin": has_plugin,
        "keys_cfg": GDSYNC_KEYS_CFG.exists(),
    }


def list_gh_secrets(owner: str, repo: str) -> set[str] | None:
    res = run(["gh", "secret", "list", "-R", f"{owner}/{repo}", "--json", "name"])
    if res.returncode != 0:
        return None
    try:
        data = json.loads(res.stdout)
        return {item["name"] for item in data if "name" in item}
    except Exception:
        return None


def set_gh_secret(owner: str, repo: str, name: str, value: str) -> None:
    if not value:
        raise SystemExit(f"ERROR: empty value for secret {name}")
    res = run(["gh", "secret", "set", name, "-R", f"{owner}/{repo}"], input_text=value)
    if res.returncode != 0:
        raise SystemExit(f"ERROR: failed to set secret {name}: {res.stderr.strip()}")
    print(f"OK: set GitHub secret {name}")


def save_local_gdsync_keys_cfg(pub: str, priv: str) -> None:
    if not (ROOT / "addons" / "GD-Sync").is_dir():
        return
    GDSYNC_KEYS_CFG.write_text(
        f'[keys]\npublicKey="{pub}"\nprivateKey="{priv}"\n',
        encoding="utf-8",
    )
    try:
        os.chmod(GDSYNC_KEYS_CFG, 0o600)
    except OSError:
        pass
    print("OK: saved real keys to git-ignored addons/GD-Sync/keys.cfg")


def sanitize_slug(text: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9-]+", "-", text.strip().lower()).strip("-")
    return slug or "my-game"


def sanitize_pkg_segment(text: str) -> str:
    seg = re.sub(r"[^a-z0-9]+", "", text.strip().lower())
    if not seg or seg[0].isdigit():
        seg = "g" + seg
    return seg


def update_release_yml(*, game: str | None = None, itch_target: str | None = None) -> None:
    if not RELEASE_YML.exists():
        raise SystemExit(f"ERROR: missing {RELEASE_YML}")
    lines = RELEASE_YML.read_text(encoding="utf-8").splitlines()
    new_lines: list[str] = []
    saw_itch = False
    for line in lines:
        if game and re.match(r"^\s*GAME:\s*", line):
            new_lines.append(f"  GAME: {game}")
        elif itch_target is not None and re.match(r"^\s*ITCH_TARGET:\s*", line):
            new_lines.append(f'  ITCH_TARGET: "{itch_target}"')
            saw_itch = True
        else:
            new_lines.append(line)
    if itch_target is not None and not saw_itch:
        inserted: list[str] = []
        for line in new_lines:
            inserted.append(line)
            if re.match(r"^\s*GAME:\s*", line):
                inserted.append(f'  ITCH_TARGET: "{itch_target}"')
        new_lines = inserted
    RELEASE_YML.write_text("\n".join(new_lines) + "\n", encoding="utf-8")


def update_export_presets(*, unique_name: str | None = None, title: str | None = None) -> None:
    if not EXPORT_PRESETS.exists():
        raise SystemExit(f"ERROR: missing {EXPORT_PRESETS}")
    meta = read_export_meta()
    cur_pkg = meta.get("package/unique_name", "")
    lines = EXPORT_PRESETS.read_text(encoding="utf-8").splitlines()
    new_lines: list[str] = []
    for line in lines:
        if unique_name and line.startswith('package/unique_name="'):
            if cur_pkg and cur_pkg != PLACEHOLDER_PKG and cur_pkg != unique_name:
                print(
                    f"KEEP: package/unique_name is already {cur_pkg} "
                    "(not changed so Android updates stay compatible)"
                )
                new_lines.append(line)
            else:
                new_lines.append(f'package/unique_name="{unique_name}"')
        elif title and line.startswith('package/name="'):
            safe_title = title.replace('"', "")
            new_lines.append(f'package/name="{safe_title}"')
        else:
            new_lines.append(line)
    EXPORT_PRESETS.write_text("\n".join(new_lines) + "\n", encoding="utf-8")


def update_project_title(title: str) -> None:
    if not PROJECT_GODOT.exists():
        return
    safe_title = title.replace('"', "")
    txt = PROJECT_GODOT.read_text(encoding="utf-8")
    new_txt, count = re.subn(
        r'^config/name=".*"$',
        f'config/name="{safe_title}"',
        txt,
        count=1,
        flags=re.M,
    )
    if count:
        PROJECT_GODOT.write_text(new_txt, encoding="utf-8")


def ensure_pages_and_tag_rule(owner: str, repo: str) -> None:
    res = run(["gh", "api", "-X", "POST", f"repos/{owner}/{repo}/pages", "-f", "build_type=workflow"])
    if res.returncode != 0:
        res2 = run(["gh", "api", "-X", "PUT", f"repos/{owner}/{repo}/pages", "-f", "build_type=workflow"])
        if res2.returncode != 0:
            print(f"WARN: could not set GitHub Pages to GitHub Actions: {res2.stderr.strip()}")
        else:
            print("OK: GitHub Pages set to GitHub Actions")
    else:
        print("OK: GitHub Pages enabled (GitHub Actions)")

    # 2. Allow github-pages deployments from PR branches, main/master, and v* tags
    env_payload = json.dumps({"deployment_branch_policy": None})
    res_env = run(
        [
            "gh",
            "api",
            "-X",
            "PUT",
            f"repos/{owner}/{repo}/environments/github-pages",
            "--input",
            "-",
        ],
        input_text=env_payload,
    )
    if res_env.returncode != 0:
        print(f"WARN: could not update github-pages environment: {res_env.stderr.strip()}")
    else:
        print("OK: github-pages allows deploys from PRs, main/master, and v* tags")


def read_bw_item(item_name: str) -> dict:
    if not which("bw"):
        raise SystemExit("ERROR: Bitwarden CLI (`bw`) is not on PATH.")
    if not os.environ.get("BW_SESSION"):
        raise SystemExit("ERROR: BW_SESSION is not set. Unlock Bitwarden CLI first.")
    res = run(["bw", "get", "item", item_name])
    if res.returncode != 0:
        raise SystemExit(f"ERROR: could not read Bitwarden item '{item_name}': {res.stderr.strip()}")
    return json.loads(res.stdout)


def cmd_check(_args: argparse.Namespace) -> int:
    gh_bin = which("gh")
    user = gh_user()
    origin = git_origin()
    gh_repo = parse_github_repo(origin)
    rel_env = read_release_env()
    exp_meta = read_export_meta()
    gdsync = check_gdsync_project()

    def line(ok: bool, label: str, detail: str) -> None:
        mark = "OK" if ok else "MISSING"
        print(f"[{mark}] {label}: {detail}")

    line(bool(gh_bin), "GitHub CLI (gh)", gh_bin or "install from cli.github.com")
    line(bool(user), "GitHub login", f"signed in as {user}" if user else "run `gh auth login --web`")
    line(bool(gh_repo), "GitHub remote", f"{gh_repo[0]}/{gh_repo[1]}" if gh_repo else "not connected (run --init-repo)")

    game_val = rel_env.get("GAME", "")
    line(bool(game_val) and game_val != PLACEHOLDER_GAME, "release.yml GAME", game_val or "missing")

    pkg_val = exp_meta.get("package/unique_name", "")
    line(bool(pkg_val) and pkg_val != PLACEHOLDER_PKG, "Android package ID", pkg_val or "missing")

    title_val = exp_meta.get("package/name", "")
    line(bool(title_val) and title_val != PLACEHOLDER_TITLE, "Android app name", title_val or "missing")

    if gh_repo and user:
        owner, repo = gh_repo
        pages_res = run(["gh", "api", f"repos/{owner}/{repo}/pages"])
        pages_ok = False
        if pages_res.returncode == 0:
            try:
                pages_ok = json.loads(pages_res.stdout).get("build_type") == "workflow"
            except Exception:
                pass
        line(pages_ok, "GitHub Pages", "GitHub Actions" if pages_ok else "not set to GitHub Actions (run --init-repo)")

        env_res = run(["gh", "api", f"repos/{owner}/{repo}/environments/github-pages"])
        deploy_ok = False
        if env_res.returncode == 0:
            try:
                env_data = json.loads(env_res.stdout)
                deploy_ok = env_data.get("deployment_branch_policy") is None
            except Exception:
                pass
        line(deploy_ok, "Pages deploy policy", "allows PRs, branches, and tags" if deploy_ok else "restricted (run --init-repo to allow PR + branch + tag deploys)")

        sec = list_gh_secrets(owner, repo)
        if sec is None:
            print("[WARN] GitHub Secrets: could not list (check repo permissions)")
        else:
            android_need = {"ANDROID_KEYSTORE_B64", "ANDROID_KEY_ALIAS", "ANDROID_KEY_PASSWORD"}
            android_have = android_need & sec
            line(
                android_have == android_need,
                "Android signing secrets",
                "all 3 set"
                if android_have == android_need
                else f"missing {', '.join(sorted(android_need - android_have))} (run --setup-android --generate; Web/PC still ship without them)",
            )

            if gdsync["installed"]:
                line(
                    gdsync["autoload"] and gdsync["editor_plugin"],
                    "GD-Sync plugin in project.godot",
                    "autoload + editor_plugins enabled"
                    if (gdsync["autoload"] and gdsync["editor_plugin"])
                    else f"autoload={gdsync['autoload']}, editor_plugins={gdsync['editor_plugin']}",
                )
                gds_need = {"GDSYNC_PUBLIC_KEY", "GDSYNC_PRIVATE_KEY"}
                gds_have = gds_need & sec
                hint = (
                    "run --setup-gdsync --from-keys-cfg"
                    if gdsync["keys_cfg"]
                    else "run --setup-gdsync --prompt-gui (or paste in Godot Project -> Tools -> GD-Sync first)"
                )
                line(
                    gds_have == gds_need,
                    "GD-Sync GitHub secrets",
                    "both set" if gds_have == gds_need else f"missing {', '.join(sorted(gds_need - gds_have))} ({hint})",
                )
            else:
                print("[SKIP] GD-Sync: not installed (solo game or before card G5)")

            itch_target = rel_env.get("ITCH_TARGET", "")
            has_butler = "BUTLER_API_KEY" in sec
            if itch_target and has_butler:
                print(f"[OK] itch.io auto-publish: {itch_target} + BUTLER_API_KEY set")
            elif itch_target or has_butler:
                print(
                    f"[MISSING] itch.io auto-publish: ITCH_TARGET={itch_target or '(unset)'}, "
                    f"BUTLER_API_KEY={'set' if has_butler else 'missing'} (run --setup-itch --target <user>/<slug> --prompt-gui)"
                )
            else:
                print("[OPTIONAL] itch.io auto-publish: not configured (run --setup-itch --target <user>/<slug> --prompt-gui to enable)")

    return 0


def cmd_init_repo(args: argparse.Namespace) -> int:
    user = gh_user()
    if not user:
        raise SystemExit("ERROR: GitHub CLI is not signed in. Run `gh auth login --web` first.")

    repo_slug = sanitize_slug(args.repo or ROOT.name)
    title = (args.title or repo_slug.replace("-", " ").title()).strip()
    pkg = f"com.{sanitize_pkg_segment(user)}.{sanitize_pkg_segment(repo_slug)}"

    update_release_yml(game=repo_slug, itch_target=args.itch if args.itch else None)
    update_export_presets(unique_name=pkg, title=title)
    update_project_title(title)
    print(f"OK: updated release.yml (GAME={repo_slug}), export_presets.cfg ({pkg}), project.godot ({title})")

    gh_repo = parse_github_repo(git_origin())
    if not gh_repo:
        res = run(["gh", "repo", "create", repo_slug, "--public", "--source=.", "--remote=origin"])
        if res.returncode != 0:
            chk = run(["gh", "repo", "view", f"{user}/{repo_slug}", "--json", "url"])
            if chk.returncode == 0:
                url = json.loads(chk.stdout)["url"] + ".git"
                run(["git", "remote", "add", "origin", url], check=True)
                print(f"OK: attached existing GitHub repo {user}/{repo_slug}")
            else:
                raise SystemExit(f"ERROR: could not create GitHub repo: {res.stderr.strip()}")
        else:
            print(f"OK: created public GitHub repo https://github.com/{user}/{repo_slug}")
        gh_repo = (user, repo_slug)
    else:
        print(f"OK: using existing GitHub remote {gh_repo[0]}/{gh_repo[1]}")

    ensure_pages_and_tag_rule(gh_repo[0], gh_repo[1])
    return 0


def require_repo() -> tuple[str, str]:
    if not gh_user():
        raise SystemExit("ERROR: GitHub CLI is not signed in. Run `gh auth login --web` first.")
    gh_repo = parse_github_repo(git_origin())
    if not gh_repo:
        raise SystemExit("ERROR: no GitHub origin remote. Run `--init-repo` first.")
    return gh_repo


def cmd_setup_android(args: argparse.Namespace) -> int:
    owner, repo = require_repo()
    alias = args.alias or "mygame"
    ks_bytes: bytes | None = None
    ks_path_for_check: Path | None = None
    password: str | None = None

    if args.bw_item:
        item = read_bw_item(args.bw_item)
        fields = {f.get("name", "").lower(): f.get("value", "") for f in item.get("fields") or []}
        password = (item.get("login") or {}).get("password") or fields.get("password") or fields.get("keystore_password")
        alias = fields.get("alias") or fields.get("key_alias") or alias
        attachments = item.get("attachments") or []
        ks_att = next((a for a in attachments if str(a.get("fileName", "")).endswith((".keystore", ".jks"))), None)
        if not ks_att:
            raise SystemExit(f"ERROR: no .keystore/.jks attachment on Bitwarden item '{args.bw_item}'")
        att_res = subprocess.run(
            ["bw", "get", "attachment", ks_att["fileName"], "--itemid", item["id"], "--raw"],
            capture_output=True,
        )
        if att_res.returncode != 0:
            raise SystemExit("ERROR: could not download keystore attachment from Bitwarden")
        ks_bytes = att_res.stdout
    elif args.keystore:
        ks_path = Path(args.keystore).expanduser()
        if not ks_path.exists():
            raise SystemExit(f"ERROR: keystore not found: {ks_path}")
        ks_path_for_check = ks_path
        ks_bytes = ks_path.read_bytes()
        if args.password_file:
            password = Path(args.password_file).expanduser().read_text(encoding="utf-8").strip()
        elif args.prompt_gui:
            vals = gui_prompt_fields(
                "Android Keystore Password",
                f"Enter the password for {ks_path.name} (from Bitwarden). It goes straight to GitHub Secrets.",
                [("Keystore password", True)],
            )
            if not vals:
                raise SystemExit("CANCELLED: no Android keystore password entered.")
            password = vals["Keystore password"]
        else:
            require_tty_or_abort(
                "Android keystore password",
                "Pass --prompt-gui or --password-file <path>.",
            )
            password = getpass.getpass("Android keystore password: ").strip()
    elif args.generate:
        if not which("keytool"):
            raise SystemExit(
                "ERROR: `keytool` (Java 17+) is not on PATH. Install Java 17 "
                "(Windows: `winget install EclipseAdoptium.Temurin.17.JDK`, macOS: `brew install openjdk@17`, "
                "Linux: install `java-17-openjdk-headless`) or pass --keystore / --bw-item."
            )
        backup_dir = Path.home() / ".local" / "share" / "game-kit-keys" / repo
        backup_dir.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(backup_dir, 0o700)
        except OSError:
            pass
        ks_path = backup_dir / "release.keystore"
        pw_path = backup_dir / "keystore-password.txt"
        if ks_path.exists():
            raise SystemExit(f"ERROR: {ks_path} already exists. Pass --keystore {ks_path} --password-file {pw_path}.")
        password = secrets.token_urlsafe(24)
        res = run(
            [
                "keytool",
                "-genkeypair",
                "-v",
                "-keystore",
                str(ks_path),
                "-alias",
                alias,
                "-keyalg",
                "RSA",
                "-keysize",
                "2048",
                "-validity",
                "10000",
                "-storepass",
                password,
                "-keypass",
                password,
                "-dname",
                f"CN={repo}, O={owner}",
            ]
        )
        if res.returncode != 0:
            raise SystemExit(f"ERROR: keytool failed: {res.stderr.strip()}")
        pw_path.write_text(password + "\n", encoding="utf-8")
        try:
            os.chmod(ks_path, 0o600)
            os.chmod(pw_path, 0o600)
        except OSError:
            pass
        ks_path_for_check = ks_path
        ks_bytes = ks_path.read_bytes()
        print(f"OK: generated real release keystore outside repo: {ks_path}")
        print(f"IMPORTANT: back up {ks_path} and {pw_path} to Bitwarden + USB, then delete {backup_dir}.")
    else:
        raise SystemExit("ERROR: pass one of --generate, --keystore <path>, or --bw-item <name>.")

    if not ks_bytes or not password:
        raise SystemExit("ERROR: missing keystore data or password.")

    validate_keystore_bytes(ks_bytes, ks_path=ks_path_for_check, password=password)
    b64 = base64.b64encode(ks_bytes).decode("ascii")
    set_gh_secret(owner, repo, "ANDROID_KEYSTORE_B64", b64)
    set_gh_secret(owner, repo, "ANDROID_KEY_ALIAS", alias)
    set_gh_secret(owner, repo, "ANDROID_KEY_PASSWORD", password)
    return 0


def cmd_setup_gdsync(args: argparse.Namespace) -> int:
    owner, repo = require_repo()
    pub = ""
    priv = ""

    if args.from_keys_cfg:
        if not GDSYNC_KEYS_CFG.exists():
            raise SystemExit(
                "ERROR: addons/GD-Sync/keys.cfg not found. Paste the real keys in Godot "
                "(Project -> Tools -> GD-Sync -> Save) or run with --prompt-gui."
            )
        cfg = configparser.ConfigParser()
        cfg.read(GDSYNC_KEYS_CFG, encoding="utf-8")
        pub = cfg.get("keys", "publicKey", fallback="").strip().strip('"')
        priv = cfg.get("keys", "privateKey", fallback="").strip().strip('"')
    elif args.bw_item:
        item = read_bw_item(args.bw_item)
        fields = {f.get("name", "").lower(): f.get("value", "") for f in item.get("fields") or []}
        pub = fields.get("publickey") or fields.get("public_key") or fields.get("gdsync_public_key") or ""
        priv = fields.get("privatekey") or fields.get("private_key") or fields.get("gdsync_private_key") or ""
    elif args.prompt_gui:
        vals = gui_prompt_fields(
            "GD-Sync API Keys",
            "1. Sign in at gd-sync.com (in your normal browser) -> your game -> API Keys -> Create.\n"
            "2. Save both keys in Bitwarden.\n"
            "3. Paste the real Public Key and Private Key below. They go straight to Godot and GitHub Secrets (never chat).",
            [("GD-Sync Public Key", False), ("GD-Sync Private Key", True)],
            help_url="https://www.gd-sync.com/login",
        )
        if vals is None:
            secrets_url = f"https://github.com/{owner}/{repo}/settings/secrets/actions/new"
            raise SystemExit(
                "CANCELLED or no GUI display available. "
                f"Paste real keys in Godot (Project -> Tools -> GD-Sync -> Save) then run --setup-gdsync --from-keys-cfg, "
                f"or add GDSYNC_PUBLIC_KEY and GDSYNC_PRIVATE_KEY at {secrets_url}."
            )
        pub = vals["GD-Sync Public Key"]
        priv = vals["GD-Sync Private Key"]
    else:
        require_tty_or_abort(
            "GD-Sync keys",
            "Use --prompt-gui (opens a desktop paste box for the kid) or have the kid paste into Godot (Project -> Tools -> GD-Sync -> Save) and run --from-keys-cfg.",
        )
        pub = getpass.getpass("GD-Sync Public Key: ").strip()
        priv = getpass.getpass("GD-Sync Private Key: ").strip()

    validate_real_key("GDSYNC_PUBLIC_KEY", pub, min_len=16)
    validate_real_key("GDSYNC_PRIVATE_KEY", priv, min_len=16)

    if args.prompt_gui or args.bw_item:
        save_local_gdsync_keys_cfg(pub, priv)

    set_gh_secret(owner, repo, "GDSYNC_PUBLIC_KEY", pub)
    set_gh_secret(owner, repo, "GDSYNC_PRIVATE_KEY", priv)

    status = check_gdsync_project()
    if not (status["autoload"] and status["editor_plugin"]):
        print("WARN: enable GD-Sync in Godot (Project -> Project Settings -> Plugins -> GD-Sync -> On) so CI embeds the keys.")
    return 0


def cmd_setup_itch(args: argparse.Namespace) -> int:
    owner, repo = require_repo()
    target = args.target.strip().strip("/")
    if "/" not in target:
        raise SystemExit("ERROR: --target must look like <itch-username>/<game-slug>")

    api_key = ""
    if args.bw_item:
        item = read_bw_item(args.bw_item)
        fields = {f.get("name", "").lower(): f.get("value", "") for f in item.get("fields") or []}
        api_key = fields.get("butler_api_key") or fields.get("api_key") or (item.get("login") or {}).get("password") or ""
    elif args.key_file:
        api_key = Path(args.key_file).expanduser().read_text(encoding="utf-8").strip()
    elif args.prompt_gui:
        vals = gui_prompt_fields(
            "itch.io API Key (butler)",
            "1. Open itch.io/user/settings/api-keys in your normal browser and click Generate new API key.\n"
            "2. Save it in Bitwarden.\n"
            "3. Paste the real API key below. It is verified with itch.io and saved straight to GitHub Secrets (never chat).",
            [("itch.io API key", True)],
            help_url="https://itch.io/user/settings/api-keys",
        )
        if vals is None:
            secrets_url = f"https://github.com/{owner}/{repo}/settings/secrets/actions/new"
            raise SystemExit(
                f"CANCELLED or no GUI display available. Add BUTLER_API_KEY at {secrets_url} "
                "or run --setup-itch interactively in a terminal."
            )
        api_key = vals["itch.io API key"]
    else:
        require_tty_or_abort(
            "itch.io API key",
            "Use --prompt-gui (opens a desktop paste box for the kid) or --bw-item <name>.",
        )
        api_key = getpass.getpass("itch.io API key (from itch.io/user/settings/api-keys): ").strip()

    validate_real_key("BUTLER_API_KEY", api_key, min_len=20)
    itch_user = verify_itch_api_key(api_key)
    print(f"OK: verified real itch.io API key (account: {itch_user})")

    update_release_yml(itch_target=target)
    print(f"OK: set ITCH_TARGET={target} in .github/workflows/release.yml")
    set_gh_secret(owner, repo, "BUTLER_API_KEY", api_key)
    print(
        f"OK: next `ship` will auto-publish Web, Windows, Linux, and Android to "
        f"https://{target.split('/')[0]}.itch.io/{target.split('/')[1]}"
    )
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description="Automatic release setup for Game Kit.")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--check", action="store_true", help="Check GitHub, Pages, Android, GD-Sync, and itch.io readiness.")
    g.add_argument("--init-repo", action="store_true", help="Customize starter files, create public GitHub repo, enable Pages + v* tag rule.")
    g.add_argument("--setup-android", action="store_true", help="Set ANDROID_* GitHub Secrets from --generate, --keystore, or --bw-item.")
    g.add_argument("--setup-gdsync", action="store_true", help="Set GDSYNC_* GitHub Secrets from --from-keys-cfg, --prompt-gui, or --bw-item.")
    g.add_argument("--setup-itch", action="store_true", help="Verify itch.io API key, set ITCH_TARGET in release.yml, and set BUTLER_API_KEY secret.")

    p.add_argument("--repo", help="GitHub repo slug (for --init-repo).")
    p.add_argument("--title", help="Game display title (for --init-repo).")
    p.add_argument("--itch", help="Optional itch.io target <user>/<slug> (for --init-repo).")
    p.add_argument("--target", help="itch.io target <user>/<slug> (for --setup-itch).")
    p.add_argument("--generate", action="store_true", help="Generate a new Android release keystore via keytool.")
    p.add_argument("--keystore", help="Path to an existing Android release.keystore.")
    p.add_argument("--alias", default="mygame", help="Android keystore alias (default: mygame).")
    p.add_argument("--password-file", help="Path to a file containing the Android keystore password.")
    p.add_argument("--from-keys-cfg", action="store_true", help="Read real GD-Sync keys from local addons/GD-Sync/keys.cfg.")
    p.add_argument("--prompt-gui", action="store_true", help="Open a native desktop pop-up so the kid can paste real keys safely.")
    p.add_argument("--key-file", help="Path to a file containing BUTLER_API_KEY.")
    p.add_argument("--bw-item", help="Bitwarden item name (requires `bw` CLI and BW_SESSION).")

    args = p.parse_args()
    if args.check:
        return cmd_check(args)
    if args.init_repo:
        return cmd_init_repo(args)
    if args.setup_android:
        return cmd_setup_android(args)
    if args.setup_gdsync:
        return cmd_setup_gdsync(args)
    if args.setup_itch:
        if not args.target:
            raise SystemExit("ERROR: --setup-itch requires --target <itch-user>/<game-slug>")
        return cmd_setup_itch(args)
    return 1


if __name__ == "__main__":
    sys.exit(main())
