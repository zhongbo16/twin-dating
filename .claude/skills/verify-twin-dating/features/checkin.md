# Check-in after meeting

After a mutual match meets, each person can leave a private check-in: how comfortable it felt, how it compared to what they expected, and whether they'd see the person again. "Maybe" means "I need to know more": the person stays in Matches with the chat one tap away, and the app shows what's still open to ask. The answer can be updated later. Nothing here is ever shown to the other person or said by the twin to anyone. Pairs where both answered feed the north-star metric.

## Sub-features

- `checkin-form` comfort 1–5, compared to expected (As expected / Better / Different), see again (Yes / Maybe / No), optional note.
- `checkin-maybe` "Take your time" with up to three open questions and `Message <name>`.
- `checkin-no` thank-you screen; the person moves to Past as "Checked in".
- `checkin-update` reopening the form shows the previous answers; saving replaces them.
- `checkin-private` the other person's view never contains this answer; the twin's facts never contain check-in notes.
- `north-star` `python3 eval/meet_metrics.py <db>` reports pairs where both still want to know each other.

## How to get to it (user POV)

- Matches: `We met` on a mutual match (`#/checkin/<talk>`); later `Update` on the same row.

## Driving it with verify.sh and Chrome

Preconditions:

- A mutual match for Alex (see decide-and-match.md). Mutates check-ins.

- **Form.** Open `#/checkin/<talk>`: heading `How did it feel?`, the privacy line, three segmented controls, `Save`.
- **Maybe.** Choose `Different` and `Maybe`, then `Save`. The page shows `Take your time`, a `Still to find out` card (when there are open points) and `Message <name>`. Matches keeps the person under mutual with "You met · taking your time" and an `Update` button.
- **Update.** Choose `Update`: the form opens with `Different` and `Maybe` selected. Choose `Yes`, `Save`. `final-db.json` holds one check-in for this pair from Alex, with `again` `yes`.
- **Private.** `verify.sh api GET "/api/talk?uid=<other>&id=<talk>"`: `my_checkin` is `null`. `verify.sh api GET "/api/me?uid=demo_alex"` may list the new notes under `learned`, but no twin chat line ever repeats them.
- **North star.** After cleanup, `python3 eval/meet_metrics.py .verify/<run>/artifacts/final-db.json`: one check-in, zero pairs (demo people don't check in), `n/a` north star.
- **Proof.** Screenshots of the form, the maybe screen, Matches; the other user's talk JSON; the metrics output.

## Gotchas

- Demo people never check in, so the north star stays `n/a` in a demo run; that is expected.
- A check-in from a non-mutual talk is accepted by the API but the UI offers it only from mutual rows.
