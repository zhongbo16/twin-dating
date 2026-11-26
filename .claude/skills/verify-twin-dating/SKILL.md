---
name: verify-twin-dating
description: Drive the twin-dating web app the way a user does and capture proof. Launches an isolated instance (own port, fresh seeded database, local model offline by default), drives it through its JSON API and through Chrome, and saves evidence. Use whenever a change touches app/ (engine, server, static UI) and you need to show it works, or when asked to verify, smoke-test, screenshot or demo a twin-dating feature.
---

# Verify twin-dating

twin-dating is a single-page web app (vanilla JS, hash routes) served by `app/server.py` (Python stdlib) with a JSON API under `/api/*`. Every request carries the user id: `?uid=` on GET, `"uid"` in the POST body. The demo user is `demo_alex`; 20 demo people are seeded with him, with ids like `bot_sam` (read them from `cards[].person.id` or a talk's `a`/`b`, don't guess).

All commands below run from the repo root. The driver is `.claude/skills/verify-twin-dating/scripts/verify.sh` (call it `V` below).

## Launch

```bash
V=.claude/skills/verify-twin-dating/scripts/verify.sh
$V launch        # prints: ready: http://127.0.0.1:8799  run: <id>  db: .verify/<id>/db.json  artifacts: ...
$V run-day       # Alex's twin has today's first chats; waits until done (~15 s offline)
```

- Fresh database every run (seeded from `engine.seed()`): Alex is onboarded, has a twin, and skipped the work-hours question.
- Port 8799 by default (`VERIFY_PORT` to change). The driver refuses 8765, which is the user's own instance on `app/data/db.json`. Never point a run at that database or port.
- Model offline by default (`OLLAMA_URL=http://127.0.0.1:1`): every AI step uses its scripted fallback, so runs are deterministic and fast. To prove behavior of the real local model, launch with `VERIFY_OLLAMA_URL=http://127.0.0.1:11434` (Ollama must be running; chats then take minutes and vary run to run).
- Ready means usable: `launch` waits until `/api/status` answers for `demo_alex`.

## Doctor

Run `$V doctor` first, and again whenever anything looks off. It checks that this run's server process is alive, that it owns the port, that the API answers, which model mode is active, and that the database is the run's own copy.

## Drive

Two harnesses. Use both for UI changes; the API alone is enough for engine-only changes.

**API** (deterministic, scriptable):

```bash
$V api GET  "/api/today?uid=demo_alex"
$V api GET  "/api/talk?uid=demo_alex&id=<talk>"
$V api POST /api/decide '{"uid":"demo_alex","talk":"<talk>","choice":"meet"}'
```

Routes: GET `status me onboard today talks talk matches chat ai export`; POST `users onboard onboard/resume questions/keep block prefs agent settings run meetup decide chat opener ai ai/undo checkin nextday reset delete` (`delete` needs `"confirm":"delete"`). Errors come back as JSON with a 4xx code, and `api` exits non-zero.

**Browser** (Claude in Chrome tools, `mcp__claude-in-chrome__*`; load them in one ToolSearch call and read the claude-in-chrome skill first):

- Open `http://127.0.0.1:8799/#/start` in a new tab of your own and choose the button `Try the demo as Alex`. Or sign in as anyone: run `localStorage.setItem('uid','<uid>')` with `javascript_tool`, then `navigate` to `http://127.0.0.1:8799/?r=1#/home` (a fresh load; setting the hash and calling `location.reload()` in the same script leaves you on `#/start`).
- Navigate by hash route, not by clicking through tabs: `#/home #/twins #/twin/<talk> #/why/<talk> #/meet/<talk> #/status/<talk> #/chat/<talk> #/checkin/<talk> #/matches #/me #/ai #/onboard/<key>`.
- Find controls by their visible text with `find` (they're stable): `Read their chat`, `Plan to meet`, `I'd like to meet <name>`, `Chat first`, `Not for me`, `Answer`, `Keep for in person`, `Safety`, `Block without reporting`, `Save`. Element ids: `#go` (check-in save), `#f`/`#t` (chat composer), `#sf` (Safety), `#blk` (block).
- After editing `app/static/`, reload the tab (`location.reload()`); a hash change alone keeps the old JS. After editing Python, `cleanup` and `launch` again.
- The app shows no browser dialogs, so nothing blocks the extension.

## Evidence

Save everything under the run's artifacts directory (`$V artifacts`), named `<feature>-<step>.<ext>`.

- Drive the real user path: UI actions in Chrome, or the same POST the UI sends. Never edit `db.json` by hand to create a state.
- Capture the action and the resulting state, not just the last screen: a screenshot before and after (Chrome `screenshot` with `save_to_disk`, then copy the saved file into artifacts), plus the API JSON that shows the stored result (`$V api GET ... > "$($V artifacts)/<name>.json"`).
- Verify side effects as well as what's visible: `final-db.json` (written by cleanup) holds `decisions`, `checkins`, `reports`, users' `blocked` and `in_person`.
- Check the browser console for errors after each page (`read_console_messages`, pattern `Error|Uncaught`).
- Product rules a proof must not break (see CLAUDE.md): the other person's "no" is never visible (a yes that isn't mutual shows `sent`, then `closed`); a block looks like `closed` to both sides; check-in answers are never shown to the other person; twins never accept an invite for their person.

## Cleanup

`$V cleanup` stops only the server this run started (by its recorded pid), copies the final database and server log into artifacts, and removes the scratch files. Evidence stays in `.verify/<run>/artifacts/` (gitignored). Close any Chrome tab you opened. If a launch fails half-way, run `cleanup` before retrying.

## Feature map

`features/README.md` indexes the user-facing features with a recipe each. A proof that drives one convenient entry point is incomplete when the map lists others. Keep the map current with `/pstack:maintain-verification-skill` when the app changes.
