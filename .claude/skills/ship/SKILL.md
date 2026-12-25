---
name: ship
description: Use when the kid says "ship", "release", "publish", "put it online", "update my phone", "Android build", "itch.io", or a card or fix ends with "ship it". Checks repo/build readiness, commits, tags, and pushes a release, checks the 4 GitHub builds, and gives optional itch.io upload steps.
---

# Ship: release a version

You do every git step. The kid only says "go" and clicks **Allow** on each pop-up. Never ask the kid to type a command.

## 0. Automatic preflight (run before tagging)
Run `python3 tools/setup_release.py --check` (on Windows `py tools/setup_release.py --check`). Fix any `[MISSING]` line automatically — the kid only clicks **Allow** on pop-ups, never edits YAML or GitHub Settings by hand:

1. **GitHub login missing:** run `gh auth login --hostname github.com --git-protocol https --web --scopes workflow`, then `gh auth setup-git` (without the `workflow` scope, GitHub refuses the build file) (kid signs in with GitHub from Bitwarden in their normal browser).
2. **No GitHub remote, placeholders (`GAME: my-game`, `com.nicknamegames.mygame`), or GitHub Pages / `v*` rule missing:** run:
   `python3 tools/setup_release.py --init-repo --repo <repo-slug> --title "<Game Title>"`
   This updates `release.yml`, `export_presets.cfg`, and `project.godot`, creates the public GitHub repo, enables GitHub Pages (**GitHub Actions**), and adds the `v*` tag rule.
3. **Android signing secrets missing:** ask the kid: "Set up Android phone builds now, or ship Web + PC first?"
   - **Now:** run `python3 tools/setup_release.py --setup-android --generate` (or `--bw-item <item>` if a keystore is already in Bitwarden, or `--keystore <path>`). It sets `ANDROID_KEYSTORE_B64`, `ANDROID_KEY_ALIAS`, and `ANDROID_KEY_PASSWORD` without printing them and saves a backup outside the repo for Bitwarden + USB.
   - **Later:** continue — Web, Windows, and Linux still release cleanly (`release.yml` skips Android softly until the 3 secrets exist).
4. **GD-Sync secrets missing (online games only):** if `addons/GD-Sync/` exists:
   - Check `[editor_plugins]` includes `"res://addons/GD-Sync/plugin.cfg"`.
   - If `addons/GD-Sync/keys.cfg` exists locally, run `python3 tools/setup_release.py --setup-gdsync --from-keys-cfg` to push `GDSYNC_PUBLIC_KEY` and `GDSYNC_PRIVATE_KEY` straight to GitHub Secrets (never printed).
   - If `keys.cfg` does not exist yet, say: "Online rooms work only in Godot until we run the `online` skill."
5. **itch.io (optional):** if the kid wants automatic itch.io publishing on every `ship`, run section 5 before pushing the tag.

Remember to stage `.github/workflows/release.yml`, `export_presets.cfg`, and `project.godot` in step 3 if `--init-repo` or `--setup-itch` updated them.

Pages must be on **before** the tag. If `--check` says Pages or the `v*` rule is missing after the first push, run `--init-repo` again. If GitHub refuses that, the kid clicks: **Settings → Pages → Source: GitHub Actions**, then **Settings → Environments → github-pages → Selected branches and tags → add a Tag rule `v*`**.

## 1. Ready?
1. `git status`. Nothing changed and no new commits since the last tag? Say "Nothing new to ship." Stop.
2. Run the checks: `godot --headless --import`, then `godot --headless --quit-after 60`. Errors → use `bug`. Stop.
3. Tests in `tools/` (for example `python3 tools/net_test.py`)? Run them yourself. They fail → run the same test on the last released tag (`git worktree add .godot/last <tag>`, then `git worktree remove --force .godot/last`).
   - It passes there → the new change broke it. Use `bug`. Stop.
   - It fails there too → this computer blocks the test, not the change. Tell the kid in 1 line, in game words. Use the kid's own 2-window play test instead, and go on.
4. A step the kid has not played yet? Ask for one ▶ Play round first.
4b. Docs match? Each `Added:` line that changes controls or rules is in `README.md`. Each `Fixed:` line that players may meet is in `FAQ.md`. Missing → do `feature` step 5.3 or `bug` step 5 first.
5. **Quiz: does the kid know what ships?** Read `CHANGELOG.md` since the last tag. Do not read the list to the kid. Ask, one at a time:
   - "What is new in this version? Say it in your own words."
   - "Pick one change. How does it work?"
   - "Who will get it, and where?" (web, phone, PC)
   Wrong or unsure → a hint as in `game-plan` 3.4, never the answer. After 3 hints, do step 4 of `game-plan` 3.4: the kid asks you a question. Do not ship a change the kid cannot explain.

## 2. Pick the version
Read `git tag --sort=-v:refname`. Ask the kid: "Is this only fixes, or something new?" Their answer picks the number:
- Only fixes → the patch goes up: `v1.2.0` → `v1.2.1`
- New features → the minor goes up: `v1.2.1` → `v1.3.0`
- The first playable → `v0.1.0`, or the next free minor if older tags exist.

In `CHANGELOG.md`, change "not released yet" to the version and today's date.

## 3. Tell the kid, then go
Say, in 3 lines:
> Ready to ship **v1.2.1**: <the 1–3 changes>.
> I'll save it (commit), name it (tag), and send it to GitHub (push). Claude Code shows a pop-up for the name and the send. Click **Allow** each time.
> Say **go**.

After `go`:
1. `git add` the changed files by name. Never `git add -A`. Never add secrets (`keys.cfg`, `*.keystore`).
2. `git commit -m "v1.2.1: <one line>"`. Lines in this version with `(#N)`? Add one more `-m "Fixes #N"` for each, so GitHub closes those issues. Nothing left to commit (save points have it all)? Use `git commit --allow-empty` with the same messages.
3. `git tag v1.2.1 -m "v1.2.1"` (exactly this form, so the pop-up matches)
4. `git push` (the very first push of a new repo: `git push -u origin HEAD`), then `git push origin v1.2.1`
5. Check that it arrived: `git ls-remote --tags origin` must list the version. "Everything up-to-date" can hide a failed push.

GitHub itself refuses the tag (`403`, common in cloud sessions)? The kid makes it in the browser: repo page → **Releases → Draft a new release → Choose a tag** → type `v1.2.1` → **Create new tag** → **Publish release**. That starts the same builds.

A command was denied? Do not try another form of it. Say once: "That pop-up needs a click on **Allow**. Say go when you're ready." Do not retry until the kid answers. Never ask the kid to do the git steps by hand, or a parent to change a setting. Never ask for Allow on a command that is not in this list.

## 4. After the push: the 4 platforms
One push of a `v*` tag builds all 4 platforms on GitHub (`.github/workflows/release.yml`), in about 10 minutes:

| Platform | Where the kid gets it | File on the Releases page | How to play |
|---|---|---|---|
| Web | GitHub Pages: `https://<user>.github.io/<repo>/` (the link in `README.md`) | none (the web page) | Open the link. Press Ctrl+Shift+R the first time after a new version. |
| Android | Obtainium, from the Releases page | `<game>-<version>.apk` | Obtainium → tap update. First time: add the repo URL in Obtainium. |
| Windows | The Releases page | `<game>-<version>-windows.zip` | Unzip, then double-click the `.exe`. Windows warns once: More info → Run anyway. |
| Linux | The Releases page | `<game>-<version>-linux-x86_64.tar.gz` | Extract, then double-click the `.x86_64` file (or right-click → Run as a program). |

macOS and iPhone are not supported: they need a paid Apple account.

Use plain words. Say what each new word means the first time: a **tag** is the version name; **Obtainium** is the phone app that updates the game; **Ctrl+Shift+R** makes the browser load the new version.

An online game with no GitHub secrets yet (the kid has not done the `online` skill)? Add: "Online rooms work only in Godot until we do the `online` steps."

Say:
> Sent! GitHub builds it now, about 10 minutes.
> Then play it: web — `<the Pages link>` (press Ctrl+Shift+R once). Phone — Obtainium, tap update. PC — `<the Releases page link>`: Windows zip or Linux file.
> Tell me what you see.

Check that all 4 built: the Releases page for the new version has 3 files (apk, windows zip, linux tar.gz), and the web page shows the new version. If Android signing secrets are not added yet, the Release has 2 files (windows zip, linux tar.gz) and the Android job shows yellow/red while Web, Windows, and Linux succeed. One is missing, a build is red, or the game did not change? Use `doctor`.

## 5. Optional: automatic itch.io publishing
`.github/workflows/release.yml` includes an automatic `itch` job (`butler push`) that publishes Web (`html5`), Windows, Linux, and Android on every `ship` once configured. One-time setup:

1. In a **normal desktop browser** (Cloudflare blocks test/embedded browsers), sign in to itch.io (saved in Bitwarden):
   - Open `https://itch.io/game/new`, create a draft project (for example `<itch-user>/<game-slug>`), set Kind of project to **HTML** (with **SharedArrayBuffer support** OFF), and save.
   - Open `https://itch.io/user/settings/api-keys` → **Generate new API key**, and save it in Bitwarden (never paste it in chat).
2. Run:
   `python3 tools/setup_release.py --setup-itch --target <itch-user>/<game-slug>`
   (pass `--bw-item itch.io` if `bw` CLI is unlocked, or let the kid paste the key into the hidden terminal prompt).
3. Commit `.github/workflows/release.yml` and run `ship`. GitHub Actions automatically pushes all 4 platforms to itch.io on this and every future release.
4. First time only: on the itch.io edit page, tick **This file will be played in the browser** on the `html5` upload and switch Visibility from **Draft** to **Public**.
