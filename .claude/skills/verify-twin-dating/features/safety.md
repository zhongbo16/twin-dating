# Safety

From a chat, the user can block the other person, with or without a report reason. The blocked person is never told: for both sides the chat simply closes, exactly like any other quiet ending, and the two are never matched again. Reports are stored for review.

## Sub-features

- `safety-open` the `Safety` link opens a panel at the top of the chat.
- `safety-report` a reason chip reports and blocks in one step.
- `safety-block` `Block without reporting` blocks only.
- `safety-closed` afterwards both sides see the chat as closed; Matches moves the person to Past as `Closed`.
- `safety-never-again` future runs never pair the two.

## How to get to it (user POV)

- Matches: `Chat` on a mutual match, then `Safety` next to `Plan` in the chat header.

## Driving it with verify.sh and Chrome

Preconditions:

- A mutual match for Alex (see decide-and-match.md). Mutates blocks and reports.

- **Open.** In Chrome open `#/chat/<talk>` and choose `Safety` (`#sf`). A card `Safety` appears at the top with the line "<name> isn’t told..." and chips `Made me uncomfortable`, `Seems fake`, `Asked for money or personal details`, `Something else`, plus `Block without reporting`.
- **Report.** Choose `Made me uncomfortable`. A toast `Reported and blocked` appears and the app shows Matches with the person under Past as `Closed`.
- **Closed for both.** Reopen `#/chat/<talk>`: "This chat has closed." with `Back to Matches`. `verify.sh api GET "/api/talk?uid=<other>&id=<talk>"` shows `decision.state` `closed` (not a block-specific state). A POST to `/api/chat` from either side is refused.
- **Never again.** `verify.sh api POST /api/nextday '{"uid":"demo_alex"}'` then `verify.sh run-day`: `/api/talks?uid=demo_alex` has no new talk with that person.
- **Stored.** After cleanup, `final-db.json` has a `reports` entry `{by: demo_alex, about: <other>, reason: uncomfortable}` and Alex's `blocked` contains the other id.
- **Proof.** Screenshots of the open panel, the toast on Matches, and the closed chat; both users' talk JSON.

## Gotchas

- The panel scrolls the page to the top when opened; if it doesn't, the chips sit above the fold (a regression to report).
- `Block without reporting` writes no report; check `reports` is unchanged in that path.
