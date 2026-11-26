# Humanizer change report, v2

Process as in academic-humanizer (read → audit → rewrite → change log), with the chat adaptation in
`train/HUMANIZER.md` (v2 adds rules 6–10: privacy floor, no promises, "not yet" endings, "in person", no looks).

## Inputs
- **42 new drafts** by llama3.2:3b (`drafts_v2.jsonl`): every compatible pair that includes one of the
  10 new v2 personas, one chat each, using the v2 prompts (honest endings, "in person" for unshared topics).
- **39 v1 chats** revised for the new product rules (`revise_v1.py`, originals in `data/v1/`).

## New drafts: before / after

| | Llama drafts | Humanized |
|---|---|---|
| Avg words per message | 32.1 | 15.3 (max 34) |
| First-try checker flags (invented names 12, numbers 9, places 4, privacy 1, promise 2, pace 1, goal 2, family 1, no meet 3, long 3) | 38 | 0 |
| Template fallbacks | 3 | 0 |
| AI-tell hits (amazing, vibe, lovely, journey, non-negotiable, em-dash, "What about you", ...) | 114 | 13 (all an occasional "What about you?") |

## Patterns removed, by type
- **Invented specifics**: a Puerto Rico sailing spot, "Discovery Park", "Mt. Hood" in Eastside, a cove south
  of the breakwater, a "Harbor jazz club", Kiran Desai, Asimov, The Expanse, Three-Body Problem, The X-Files,
  Bon Iver, "I Will Survive", Monopoly, Coachella, Korean BBQ classes, ravioli, eggs benedict.
- **Invented history and numbers**: sailing with grandparents, "tried salsa last month", "7 named tomato
  plants", "50+ hours", "3-4 teaching days", "0 to 30 km/h", "in class 5 days".
- **Profile contradictions** (each one would teach the model to lie): Rowan calling themself a "girl";
  Nadia, Noor and Wren claiming the wrong pace; Iris stating a pace she never shared; Noor claiming her
  own sailboat; Jonah implying a goal he never shared.
- **Unshared topics** now said as "I'd rather talk about that in person" (Iris's pace, Nadia's and Noor's
  values) instead of vague filler. Unshared or private work hours (Tess, Diego, Ezra, Lucia) stay general,
  with no number.
- **Twin accepting for the person**: "Thursday at 6:30 sounds perfect, looking forward to it", "I'm down to
  grab a walk on Thursday". Message 10 now sounds open but leaves the decision with the person.
- **"Not yet" endings** written in each voice: message 9 names the difference kindly, message 10 agrees warmly.
- **Things the twin can't know**: "love the climbing pics", "saw your hiking pic" (twins never see photos).
- **Wrong voice**: emoji and exclamation marks from dry texters; long, earnest sentences from energetic ones;
  two people in one chat sounding alike (Nadia/Iris, Jonah/Rowan, Theo/Noor kept distinct).
- **AI tells**: reflex "That sounds amazing/lovely!", "vibe", "journey of self-discovery", "non-negotiables",
  rule-of-three padding, em-dashes, 3–4 clause sentences.

## v1 revision (63 messages in 39 chats)
- All 39 message 10s: firm acceptances ("See you Thursday at 6:30!", "Deal!", "I'll be there") rewritten as
  open but uncommitted, in the same voice and keeping the joke where there was one.
- 12 chats that now end "not yet": messages 9 and 10 rewritten.
- Nadia's 12 values answers: "still figuring that out" → "I'd rather talk about that in person".

## Kept
Every fact from the persona profiles, every planned place and time (exact), each turn's goal and order,
honest differences, and each person's own texting style. No number, place or time was changed.
All 81 chats (810 messages) pass the runtime checker with zero problems.
