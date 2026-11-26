# Humanizer change report

Input: 39 drafts written by llama3.2:3b (10 curated personas, 13 pairs x 3 chats).
Output: 39 humanized chats, all passing the runtime checker -> 360 train / 30 valid samples.

| | Drafts | Humanized |
|---|---|---|
| Avg words per message | 31.6 | 15.6 |
| Strict-checker flags (invented places/titles, numbers, family) | 12 | 0 |
| AI-tell phrases (amazing, vibe, resonate, "means a lot", em-dashes, ...) | 37 | 0 |

## Patterns removed, by type
- **Invented specifics** (most common, mostly not caught by rules): book titles and authors (Sol), podcast
  names (Ezra), bands (Mateo), a named campground and lake (Kenji), a matcha spot (Hana), a robin in a
  backyard, a guitar, a cooking class "last month".
- **Invented family and history**: "been going there with family since I was a kid", "picked it up from my dad".
- **Hidden or unknown facts stated anyway**: Ezra's work hours (he hides his weekly rhythm), Lucia's hours
  (never answered), values for Nadia (skipped). Rewritten to stay vague.
- **Contradicted profile**: Sol saying they want long-term when their goal is friendship first.
- **Escalation**: Mateo proposing dinner after the first coffee. Removed; the plan stays low-pressure.
- **Wrong voice**: emoji and sign-offs from dry texters; exclamation-heavy lines for thoughtful ones.
- **AI tells**: reflex "That sounds amazing!", "resonates", "vibe", rule-of-three padding,
  "What about you?" on every line, em-dashes, 3-4 clause sentences.

## Kept
Every fact from the persona profiles, the planned meet place and time (exact), each turn's goal and order,
honest differences (goals, pace, weekly rhythm), and each person's own texting style.
No number, place or time was changed.
