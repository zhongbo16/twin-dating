# Privacy

People control what their twin may share, can keep their job and their story out of it, and can download or delete everything stored about them. A story kept back becomes a reason to meet: the other person sees that there's a story to hear in person. Twins never say contact details, workplace or last name, health, money, past relationships or other dates, and an export never reveals another person's decision.

## Sub-features

- `share-switches` the twin setup page lists what the twin may share, including `What I do for work` and `My story (off: save it for in person)`.
- `story-in-person` with the story switch off, the other person's "What to talk about" leads with "A story <name> would rather tell you in person".
- `job-hidden` with the job switch off, cards and twin chats never show the job.
- `export` `Download my data` returns the user's own profile, chats, decisions, check-ins and reports, and nobody else's decisions or check-ins.
- `delete` `Delete my account` confirms in the page, then removes the user and everything about them; safety reports stay. Demo Alex can't be deleted (`Demo: use Reset`).

## How to get to it (user POV)

- Me → `What your twin shares` (`#/setup`).
- Me → `Download my data`, `Delete my account` (`#/me`).
- The other side: a pick's "What to talk about" (`#/why/<talk>`).

## Driving it with verify.sh and Chrome

Preconditions:

- Baseline run; `run-day` done. Deletion needs a real (non-demo) user: create one with `verify.sh api POST /api/users '{}'`, answer the five onboarding steps with `POST /api/onboard` (`"Robin, 30"`, then chips `Woman · into men`, `Riverside`, `10 mi`, `28–35`, `Start now`), save a twin with `POST /api/agent`, then `run-day <uid>`.

- **Switches.** Sign in as `demo_alex`, open `#/setup`: seven switches including `What I do for work` and `My story (off: save it for in person)`.
- **Story in person.** As a pick's person (e.g. `bot_sam`), `POST /api/agent` with `share.story` false (the same call the setup page makes). Alex's `/api/talk?...&id=<talk>` then has `points.story` null and `points.open[0].text` "A story Sam would rather tell you in person"; `#/why/<talk>` shows it first under Worth talking about.
- **Export without leaks.** As the real user, say yes to a pick under 66 (`POST /api/decide`), wait 9 s, then `verify.sh api GET "/api/export?uid=<uid>"`. Their `decision.state` is `sent`; the export's `my_decisions` holds only their own choice, and the string `"no"` appears nowhere in it.
- **Delete.** Sign in as the real user, open `#/me`, choose `Delete my account`, then `Delete everything`. A toast `Your account was deleted` shows on `#/start`. `/api/me?uid=<uid>` returns 404 `Unknown user`; Alex's `/api/talks` has no talk with them; after cleanup the uid appears nowhere in `final-db.json`.
- **Proof.** Screenshots of setup, why page, Me (demo), delete confirmation and the start page after deletion; the story before/after JSON; the export JSON.

## Gotchas

- Don't click `Download my data` in Chrome during a run: it saves a file into the user's Downloads folder. Prove the export through `GET /api/export`, the call the button makes.
- Deleting is refused while any twin chats are running; wait for `run-day` to finish.
- Demo people answer by score (66 or more is yes), so a "no" needs a pick under 66; read scores from `/api/talks` first.
