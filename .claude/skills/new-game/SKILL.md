---
name: new-game
description: Use when the kid wants to start a game ("make a game", "new game", "make a … clone"), or when there is no DESIGN.md. Takes the kid from an idea to a released v0.1.0 that plays online on all 4 platforms.
---

# New game: idea → v0.1.0

Use the gate in `game-plan` section 3: teach → plan → quiz (hints, never the answer) → approve → build. Do it for G1, and again at the start of each card G2–G7.

## 0. First run
No `DESIGN.md`? Do the first run in `AGENTS.md`. It uses the `doctor` skill.

## 0b. Start from a finished demo
The kid wants to publish or change a demo instead of starting new?
1. The kid made it, or has the maker's permission? No, or not sure → stop, and help them ask. A public repo with no license is not free to republish.
2. Clone the demo into a temp folder outside this one. Run `python3 tools/import_demo.py <demo-folder> --owner <user> --repo <slug>` (on Windows `py`). It keeps the kit files, so the copy gets its own Android app ID. Do not copy by hand.
3. Start `CHANGELOG.md` at `v0.1.0`. Skip card G1: `DESIGN.md` came with the demo. Then run the `doctor` checks and use `ship`.

## 1. The idea
- A copy of a real game ("a … clone")? Say **Not possible here**: we can't copy its name, characters, art, map, or music. Name the parts of the genre we can make. Offer an original game with those parts.
- Too big (open world, MMO, 100 players)? Offer a small version that fits the budget.
- Not kid-friendly (realistic guns, blood, gore)? Say why in one line, and offer a friendly version with the same fun (see `feature` section 1, step 5).

## 2. Card G1: design + scope (5 min)
Ask **one question at a time**. Wait for each answer.
1. 2D or 3D?
2. What are you?
3. How do you move?
4. What is the main action?
5. How do you win? How do you lose?
6. Solo only, or online (2–4 players)? If online: what does the host run (enemies, score, timer)? If solo only, skip card G5 (no GD-Sync needed).
7. A palette: show 3 choices of 5 hex colours with names. The kid picks one.

Write `DESIGN.md`. Count the steps for G2–G7. Over 65 steps? List the parts that cost the most. The kid cuts. Put the cuts in "Not in v1.0".

Show the plan for G2–G7. Quiz with 3 questions, one at a time, as in `game-plan` 3.3–3.4:
- "In your own words: what does the player do, and how do they win?"
- "Which card makes the game online, and what does the host do?"
- "After card G2, what will you see when you press F5?"

Wrong → a hint, never the answer. All right? Ask "Approve this plan?" and stop.

At the start of each card G2–G7: say what the card makes, then ask 1–2 questions about it (for example G4: "What will make you lose?"). Build after a right answer and a yes.

## 3. Cards G2–G7
Budget: about 75 minutes of your work, about 65 steps.

| Card | Budget | Steps |
|---|---|---|
| G2 Core loop | 15 min | World → `Tune` → player → movement → main action → camera → tune → stay inside the play area |
| G3 Goal | 10 min | One goal → progress display → enough for 1–3 minutes → win → a small effect |
| G4 Pressure | 10 min | One threat → its cost + a short safe time → display → lose → a 2nd threat or more speed → tune |
| G5 Online | 15 min | The kid installs GD-Sync → `scripts/net.gd` in local mode → host or join a room by a 4-digit code → sync the players → the host runs the game state → a 2-instance test. In solo, show no network text. Then the `online` skill for keys (needed by v0.1.0, so friends can join). |
| G6 Flow + sound + touch | 12 min | Start screen ("Click or tap to start") → end screen → play again 3 times → touch controls → sounds (`create-audio`) → the kid plays a full game and names one fix |
| G7 Ship | 8 min | Title + icon → the fix → `README.md` (play links, how to play, controls, "Report a bug or idea: `https://github.com/<owner>/<repo>/issues/new/choose`") and `FAQ.md` (3 questions, the kid answers each) → the GitHub settings check (section 4) → use the `ship` skill for `v0.1.0` |

Art: use `create-2d` or `create-3d`, `create-background`, and `create-environment` inside the cards. Keep each asset to 1 step.

First playable: no animation, saving, or extra levels. Over the budget? Skip the tune and effect steps.

## 4. Human-only steps
Some steps need the kid's hands in Godot. Say exactly where to click. Then stop and wait for `done`:
- G5: AssetLib → search "GD-Sync" → Download → Install → Project → Project Settings → Plugins → GD-Sync → On.
- 2-instance test: Debug → Customize Run Instances → Enable Multiple Instances → 2 → F5.
- After your edits, Godot may ask "Reload from disk?". Tell the kid once: click **Reload**.
- G7, before the first ship: automatic GitHub + Android + itch.io setup via `tools/setup_release.py`. Assume the kid uses **Bitwarden** for logins/keys and a **normal desktop browser** for sign-ins. Run `python3 tools/setup_release.py --check` first, then fix only what is `[MISSING]` (kid clicks **Allow** on pop-ups):
  1. **Not signed in to `gh`:** run `gh auth login --hostname github.com --git-protocol https --web --scopes workflow`, then `gh auth setup-git`, so the kid signs in once in their browser.
  2. **Repo, placeholders, Pages, or `v*` tag rule missing:** run `python3 tools/setup_release.py --init-repo --repo <slug> --title "<Game Title>"`. This configures `release.yml`, `export_presets.cfg`, `project.godot`, creates the public GitHub repo, enables GitHub Pages (**GitHub Actions**), and adds the `v*` tag rule.
  3. **Android signing secrets missing:** ask "Set up Android phone builds now, or ship Web + PC first?"
     - Now → run `python3 tools/setup_release.py --setup-android --generate` (or `--bw-item <item>` / `--keystore <path>`). Remind the kid/parent to save the backup keystore from `~/.local/share/game-kit-keys/<repo>/` into Bitwarden + USB and then delete that backup folder.
     - Later → continue (Web, Windows, and Linux still release cleanly without Android secrets).
  4. **Online games (`addons/GD-Sync/` exists):** use the `online` skill (`python3 tools/setup_release.py --setup-gdsync --from-keys-cfg`) so cloud builds get the GD-Sync keys.
  5. **itch.io (optional):** use `ship` section 5 (`python3 tools/setup_release.py --setup-itch --target <user>/<slug>`) to auto-publish every release to itch.io.

## 5. After v0.1.0
Ask what the kid wants next. Use `feature`, `bug`, or `game-plan` section 5 (tune).
