# Decide and match

From a pick the user opens the first-meet plan and answers: meet, chat first, or not for me. A yes is shared only if it's mutual. Until then the status is "You said yes" with a clear end ("this pick wraps up tonight"); a yes that isn't returned looks exactly the same whether the other person said no or never answered, and closes quietly after the day. Mutual matches open a chat.

## Sub-features

- `meet-plan` shows venue, time, why, and nearby alternatives.
- `decide` records meet / chat / no.
- `status-sent` waiting state with the end-of-day line.
- `status-mutual` both said yes; chat opens.
- `status-closed` an unreturned yes after the day ends; indistinguishable from a no.
- `chat` mutual chat with suggested questions and an opener idea.

## How to get to it (user POV)

- Today: `Plan to meet` on a pick (`#/meet/<talk>`).
- After answering: `See status` (`#/status/<talk>`), or Matches (`#/matches`).
- Matches: `Chat` on a mutual match (`#/chat/<talk>`).

## Driving it with verify.sh and Chrome

Preconditions:

- Baseline run; `run-day` done. Mutates decisions; launch a new run to reset.

- **Plan.** In Chrome open `#/meet/<talk>`: the heading `First meet`, the venue and time, and buttons `I'd like to meet <name>`, `Chat first`, `Not for me`.
- **Say yes.** Choose `I'd like to meet <name>` (or `verify.sh api POST /api/decide '{"uid":"demo_alex","talk":"<talk>","choice":"meet"}'`). Status shows `You said yes` and the line ending "Either way, this pick wraps up tonight."
- **Mutual.** Wait 9 seconds (demo people answer after 8). For a pick with score 66 or more, `/api/talk` shows `decision.state` `mutual` and Matches lists the person under mutual with `Chat` and `We met`.
- **No looks like silence.** For a pick under 66 the demo person says no: `decision.state` stays `sent`. After `verify.sh api POST /api/nextday '{"uid":"demo_alex"}'` it becomes `closed`, the same as for a pick nobody answered. No screen or JSON field for Alex reveals a no.
- **Chat.** Open `#/chat/<talk>` for the mutual match, type in `Message <name>`, send; the demo person's reply appears (scripted offline).
- **Proof.** Screenshots of meet plan, status after yes, Matches after mutual; decision JSON from both users' views.

## Gotchas

- Picks depend on the fresh seed and the day; read talk ids and scores from the API each run instead of hard-coding them.
- `nextday` moves the app's clock for everyone in this run's database only.
- The chat page for a non-mutual talk shows "Chat opens once you both say yes." That is correct, not a failure.
