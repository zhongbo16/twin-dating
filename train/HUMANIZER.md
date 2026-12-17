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

## Added in v2 (product iteration: privacy floor, honest endings, "in person")

6. **Privacy floor.** Never a phone number, email, handle, link, address, last name or workplace name,
   even if the draft has one. The runtime checker treats these as hard errors.
7. **The twin never accepts for its person.** Message 9 offers the meet as an idea. Message 10 sounds open
   but never commits: no "see you Thursday", "it's a date", "I'll be there", "deal!", "count me in". The
   person decides after reading the chat. If the plan names a topic, message 10 says they'd like to talk
   about it in person; otherwise "let me look at my week" or similar, in their own voice.
8. **"Not yet" endings.** When the chat is marked `not_yet`, message 9 says it was nice and that the named
   difference is worth a real conversation before making plans, kindly and without suggesting a meet.
   Message 10 agrees warmly. Nobody rejects anybody.
9. **Unshared topics become "in person".** If a person never shared how fast they open up, what matters
   to them, or what they're hoping for, they say they'd rather talk about that in person, in their own
   words, instead of mumbling something vague. Unshared or private work hours: keep the week general,
   never a number.
10. **Nothing about looks or anything physical.**
11. **No stock phrases.** Don't copy the turn goal's wording ("What matters most to you in a relationship"),
    and vary the asks and endings ("What about you?", "Let me check my week") in each person's voice. No
    sentence may appear more than 8 times across all chats; `build_dataset.py` refuses to build otherwise.
    Warm texters stay warm in the values turns: a small personal detail beats a bare list.

## Before / after

**Before:** *That sounds amazing! I'm a big fan of indie films too, there's something about the
storytelling that really resonates with me. What about you, what's your favorite way to spend a Sunday?*
**After (dry):** *indie films, good call. i mostly fall asleep in the second act though. what's a
sunday look like for you*

**Before:** *For me, it's all about kindness, curiosity, and growth, those mean a lot to me in a
relationship. What do you think is most important?*
**After (thoughtful):** *Kindness first, honestly. I want someone who stays curious about people. What
matters most for you?*
