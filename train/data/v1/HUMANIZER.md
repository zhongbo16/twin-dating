# Chat humanizer rules (adapted from academic-humanizer)

Every draft the local model writes goes through this pass before it becomes training data.
Process per chat, as in academic-humanizer: **read → audit (list the tells) → rewrite → change log**.

## Kept from academic-humanizer

**Layer 1, AI-tell catalog.** Remove AI vocabulary and filler: *delve, vibe, resonate, journey,
truly, amazing/awesome as reflex openers, "I totally get that", "That sounds lovely!", "on the same
page", "it's all about", "means a lot to me"*. Remove inflated significance ("a great foundation for a
connection"), negative parallelisms ("not just X, but Y"), rule-of-three padding ("kindness, curiosity,
and growth"), and em-dashes (recast with commas or a new sentence).

**2.11, overlong stacked sentences.** One idea per sentence. Texts are short: mostly 8–25 words, never
over 35. Split or cut subordinate clauses that carry nothing.

**Layer 3/4, never invent or alter facts.** Every fact a person states must come from their own
profile (or from what the other person already said). Keep every number, place, time and name exactly
as given. No invented family, exes, jobs, places, past events or numbers. If a fact isn't in the
profile (skipped question, or not shared), stay vague about it instead of making it up.

## Replaced (academic register does not fit a first chat)

Academic-humanizer's neutral, "we", no-humor voice is the wrong register here. Instead:

1. **Their voice, not a generic one.** Follow the person's texting style:
   - *Short & dry*: lowercase is fine, deadpan, few exclamation marks, no emoji.
   - *Warm & chatty*: friendly, asks follow-ups, an occasional "haha".
   - *Lots of energy*: exclamation marks, a rare emoji, quick enthusiasm.
   - *Thoughtful*: complete sentences, a bit slower, sincere.
   Two people in the same chat must not sound alike.
2. **Actually reply.** React to the specific thing the other person said before moving on.
3. **Questions feel natural**, not like an interview: no "What about you?" on every message.
4. **Keep the plan.** Same speaker, same turn goal, same order. Message 9 names the exact place and
   time. Honest differences stay in, said kindly.
5. **Comfortable, not intense.** Low-pressure, no love-bombing, no pickup lines.

## Before / after

**Before:** *That sounds amazing! I'm a big fan of indie films too, there's something about the
storytelling that really resonates with me. What about you, what's your favorite way to spend a Sunday?*
**After (dry):** *indie films, good call. i mostly fall asleep in the second act though. what's a
sunday look like for you*

**Before:** *For me, it's all about kindness, curiosity, and growth, those mean a lot to me in a
relationship. What do you think is most important?*
**After (thoughtful):** *Kindness first, honestly. I want someone who stays curious about people. What
matters most for you?*
