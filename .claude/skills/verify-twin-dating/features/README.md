# twin-dating verification map

The maintained source for verifying twin-dating's user-facing behavior. Read this index before driving the app, then use the matching feature file as the recipe.

## Baseline preconditions

- A run started with `verify.sh launch` at `http://127.0.0.1:8799`, on its own fresh database under `.verify/<run>/`, model offline unless the recipe says otherwise.
- `verify.sh doctor` passes.
- `verify.sh run-day` has finished for `demo_alex` (most recipes need today's chats and picks).
- Never drive port 8765 or `app/data/db.json`: that is the user's own instance.

## Driving conventions

- Start every recipe from the baseline. A recipe that mutates state (decide, check in, block) says so; launch a new run to get back to baseline.
- Talk ids differ per run. Read them from the API first: `verify.sh api GET "/api/today?uid=demo_alex"` (`cards[].talk`) or `/api/talks` (`talks[].id`, with `status`, `score`, `fit`).
- Prefer visible button text and hash routes over coordinates.
- Demo people answer a decision by script: score 66 or more means yes, and their answer becomes visible 8 seconds later.

## Proof and skip reporting

- Pair each UI step with its API state: a screenshot of the screen and the JSON that backs it.
- Mutations are proven from a second view (another route, the other user's API view, or `final-db.json`).
- Record the feature file and entry point with every artifact name.
- Report an unreachable path with the command tried and the unmet precondition. Don't report a skipped entry point as verified through another one.

## Feature entry contract

Each feature file has an H1 title and one paragraph, then exactly four H2 sections: `Sub-features`, `How to get to it (user POV)`, `Driving it with verify.sh and Chrome` (starting with `Preconditions:`), and `Gotchas`. No implementation details beyond the handles needed to drive it.

## Features

- [Today](./today.md): today's picks, the live chat card, and questions the twin couldn't answer (answer or keep for in person).
- [Twin chats](./twin-chat.md): reading a first chat between twins, honest endings, and what's worth talking about.
- [Decide and match](./decide-and-match.md): planning to meet, saying yes, the waiting state, mutual matches and chat.
- [Check-in after meeting](./checkin.md): the private check-in, "maybe" as "need to know more", and the north-star metric.
- [Safety](./safety.md): block and report from a chat, and what each side sees afterwards.
- [Privacy](./privacy.md): what the twin may share (job, story), a story kept for in person, download and delete my data.
