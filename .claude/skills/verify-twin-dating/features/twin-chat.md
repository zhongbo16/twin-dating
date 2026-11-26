# Twin chats

Each day the user's twin has a ten-message first chat with up to three people's twins. The user can read it (live or replayed), see a fit score with per-message signals, and open "What to talk about": real differences and things the twin couldn't answer, each with a question to ask in person. Twins never accept a meet for their person, and pairs with a modest fit and a real difference end with "worth a real talk first" instead of an invite.

## Sub-features

- `chat-read` shows all ten messages in order, with the live score and topic progress.
- `chat-ending-meet` message 9 offers the planned meet as an idea; message 10 sounds open but commits to nothing.
- `chat-ending-not-yet` with fit below 65 and a real difference (pace, weeks, hopes), message 9 names the difference and suggests no meet; message 10 agrees warmly.
- `chat-unshared` a topic the speaker never shared is said as "rather talk about that in person", or kept general with no number for work hours.
- `why-points` What to talk about lists differences and open questions, each with an ask.

## How to get to it (user POV)

- Today: `Read their chat` on a pick.
- Twins tab (`#/twins`): any chat in the list; `Show everyone else` for the rest.
- From a chat, the link to What to talk about (`#/why/<talk>`).

## Driving it with verify.sh and Chrome

Preconditions:

- Baseline run; `run-day` done. For model behavior rather than fallbacks, launch with `VERIFY_OLLAMA_URL=http://127.0.0.1:11434`.

- **List chats.** `verify.sh api GET "/api/talks?uid=demo_alex"`: entries with `status` `done` or `passed`, `score`, `fit`.
- **Read one.** `verify.sh api GET "/api/talk?uid=demo_alex&id=<talk>"`: `messages` has 10 items. In Chrome open `#/twin/<talk>`: ten bubbles, the score at the top.
- **Ending, meet.** For a talk whose fit is 65 or more: message 9 names the meetup venue; message 10 contains none of "it's a date", "see you", "I'll be there", "count me in".
- **Ending, not yet.** For a talk below 65 that lists a difference in `score.diff` about pace, weeks or hopes: message 9 does not name the venue and mentions the difference.
- **Points.** Open `#/why/<talk>`: sections for differences and open questions, each line with a quoted ask.
- **Proof.** Screenshot of messages 8–10 for one chat of each ending, plus the talk JSON.

## Gotchas

- Offline runs use template lines (`_twin_fallback`), so wording is fixed; judge endings by the rules above, not by style.
- Score includes the twins' chat only when the model is online; offline totals come from profiles.
- Chats from a previous day replay; only today's run shows the LIVE pill.
