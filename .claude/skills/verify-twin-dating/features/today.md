# Today

Today shows what the user's twin did today: a live preview while first chats run, then one or two picks (fit %, reasons, one thing worth talking about, a low-pressure meet idea), and a card listing topics that came up in today's chats which the user never shared, each with Answer or Keep for in person.

## Sub-features

- `today-run` starts today's twin chats and shows progress, then the picks.
- `today-picks` shows 1–2 cards with fit, reasons, a talking point and a meetup.
- `today-questions` lists unshared topics that came up (Alex: "What your weeks look like").
- `today-answer` jumps straight into that one onboarding question.
- `today-keep` keeps a topic for in person: the card drops it, and the other person's talking points say the user would rather tell them in person.

## How to get to it (user POV)

- Open the app as Alex; Today is the home tab (`#/home`).
- The Today tab in the bottom bar from any page.

## Driving it with verify.sh and Chrome

Preconditions:

- Baseline run; `run-day` done.

- **Picks.** `verify.sh api GET "/api/today?uid=demo_alex"`: `run` is `done`, `cards` has 1–2 entries each with `talk`, `score`, `why`, `meetup`. In Chrome open `#/home`: the heading `Today` and one card per pick with `Read their chat` and `Plan to meet`.
- **Questions card.** The same JSON has `questions` with `{"key":"work","label":"what your weeks look like","with":[...names...]}`. In Chrome the card `Your twin couldn’t answer for you` lists `What your weeks look like` with `Answer` and `Keep for in person`.
- **Answer.** Choose `Answer`. The route becomes `#/onboard/work`, and the last twin message asks "How many hours a week do you usually work?" exactly once. Choose the chip `35–45`; `/api/onboard?uid=demo_alex` then lists `work` as answered, and after `nextday` + `run-day` the card no longer shows it.
- **Keep for in person** (mutates). On a fresh run choose `Keep for in person`. A toast `Kept for in person` appears and the card disappears. Second view: `verify.sh api GET "/api/talk?uid=<other>&id=<talk>"` for one of today's partners shows an `points.open` entry ending `(Alex would rather tell you in person)`.
- **Proof.** Screenshots of the card before and after, plus the `today` JSON before and after.

## Gotchas

- The questions card only appears after the run is `done`; it's hidden while chats are live.
- `questions` lists only topics the user never answered and didn't keep; demo Alex skipped only work hours.
- The onboarding thread keeps history: an earlier "Welcome back" message may ask the same question; the new line must not duplicate the immediately previous one.
