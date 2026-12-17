#!/usr/bin/env python3
"""Variety pass over the humanized chats (after revise_v1.py; the v1 batches are rebuilt by that script first).

  python3 train/revise_variety.py      # rewrites train/data/humanized_batch*.json in place

Why: the cleanlab check (train/check_data_cleanlab.py, report in data/cleanlab_report.md) found stock phrases the
model would memorise: the plan's own wording "What matters most to you in a relationship" in 52 of 81 chats, the
message-10 ending "Let me check/look at my week" 36 times, "What about you?" 37 times, Mateo's "loyalty, humor,
family" word for word, and warm texters sounding like thoughtful ones in the values turns. It also found
validation lines that were near copies of training lines. Each over-used sentence keeps its first 6 uses; the
rest are rewritten in the speaker's own voice with the same facts and turn goal. build_dataset.py now enforces
both limits. Running this twice changes nothing.
"""
import json
import os

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")

REVISED = {
    # msg 3: asking how fast they open up
    ("c28", 3): "whatever the market has. i keep a notebook of every dish that went wrong. how long does it take you to warm up to someone new",
    ("c29", 3): "I do! On night-shift weeks I bake way too much bread and leave loaves for the neighbors. How fast do you open up with someone new?",
    ("c34", 3): "a lot. i'm a bookseller and i hide handwritten recommendations in used books. do you warm up to people fast or slow",
    ("c35", 3): "I do! And on night-shift weeks I bake too much bread and leave loaves for the neighbors. Is it easy for you to open up to new people?",
    ("c38", 3): "When I can! On night-shift weeks I bake too much bread and leave loaves for the neighbors. How are you with new people, quick to open up or slow?",
    ("c39", 3): "Most Sundays. And I'm the guy who knows the history of every bridge downtown. Do new people get the real you right away, or later?",
    ("d23", 3): "Busy but fun! Cooking is a good trade. I've seen the same local band play eleven times, no regrets. Are you an open book with new people, or more of a slow reveal?",
    ("d26", 3): "Basically weekly, yes! I say yes to the plan and figure out the rest later. How fast do you warm up to new people?",
    ("d30", 3): "Ha, a lot. I plan my weekends around new places to eat, so the list is long. How are you with someone new, slow to open up or quick?",
    ("d34", 3): "No plans sounds nice. I plan my weekends around new places to eat, so I'm the opposite. How long does it usually take you to open up?",
    ("d37", 3): "Spaceships and birds, good combo. I host a board game night that hasn't missed a Friday in two years. Are you a quick-to-open-up person, or does it take time?",
    ("d38", 3): "Wherever there's food after, honestly. I plan my weekends around new places to eat. Do you let people in fast, or slowly?",
    ("d39", 3): "Huge! I'm the one who says yes to the plan and figures out the rest later. Are you fast or slow with new people?",
    ("d40", 3): "Mostly, yes. I know the history of every bridge downtown and will happily tell you about it. How quickly do you open up to someone new?",
    ("d42", 3): "Cookies are a solid choice. I bake too much bread on night-shift weeks and leave loaves for the neighbors. With new people, are you quick to warm up or more careful?",
    # msg 4: how fast I open up, asked back
    ("c11", 4): "Slowly. I listen for a living, and I still take my time before I share. And you?",
    ("c13", 4): "Pretty quick! I say yes to the plan and figure out the rest later. Your turn!",
    ("c19", 4): "Pretty quickly, yes! I'm an open book. Same question back to you!",
    ("c25", 4): "Instantly! I'm open right away. What's it like for you?",
    ("c27", 4): "Super quick, yes! You?",
    ("c37", 4): "Somewhere in between. Friendly fast, personal stuff slower. What's it like for you?",
    ("d01", 4): "It takes me a while, honestly. I'm quiet at first and ask a lot of questions later. And you?",
    ("d11", 4): "In between, I think. I'm friendly early, and the deeper stuff takes longer. Where do you land?",
    ("d13", 4): "Pretty fast, honestly. I'll talk to anyone at game night. Your turn.",
    ("d16", 4): "Slowly, honestly. I'm quiet at first and ask the questions later. I'm curious how it is for you.",
    ("d17", 4): "Ooh, that one I'd rather talk about in person! You first?",
    ("d18", 4): "It takes me a while, honestly. I need a few conversations first. What's it like for you?",
    ("d19", 4): "Pretty quickly, honestly. I like getting to know people. Where do you land?",
    ("d21", 4): "Somewhere in the middle. Board game nights speed it up. You?",
    ("d24", 4): "Ha, I'd rather talk about that one in person! Your turn though.",
    ("d28", 4): "Ha, that's one for when we meet! How fast are you?",
    ("d35", 4): "slow. plants trust me before people do. you",
    ("d36", 4): "Pretty fast, I'd say. I like people. And you?",
    ("d37", 4): "slowly. book talk first, everything else later. you",
    ("d40", 4): "Pretty fast! I like people. Same question to you.",
    # msg 6: my week, then asking what matters most to them (no longer the plan's exact words)
    ("c14", 6): "about 40 for me, plus birdhouses for the neighbors. what do you care about most with someone",
    ("c19", 6): "That's totally fine! My week's easy, around 38 hours. Okay, big question: what matters most to you in a partner?",
    ("c28", 6): "That makes sense. I'm around 44, with some night shifts. What do you look for in someone, deep down?",
    ("c34", 6): "A few conversations is fine. I'm around 44, nursing. What makes someone feel right to you?",
    ("c38", 6): "Nursing is a lot. My weeks run around 55 hours. What's at the top of your list in a relationship?",
    ("d01", 6): "Early trails sounds like a good reason to sleep less. I'm at about 45 hours, pretty steady, with baking whenever I can. What do you value most when you're getting to know someone?",
    ("d02", 6): "50 is a lot. Mine's steady, around 40, which leaves room for trails. What do you care about most in a partner?",
    ("d04", 6): "48 in a kitchen sounds tiring. I'm around 40, pretty steady. What's most important to you when you're getting close to someone?",
    ("d05", 6): "Mornings outside sound good. Mine are busier, about 55 hours, so Sundays matter a lot. What do you need most from a partner?",
    ("d06", 6): "Questions later sounds good to me. I work about 36 hours, so my weeks feel calm. What feels most important to you in a relationship?",
    ("d07", 6): "calm sounds nice. mine's about 50, busy. what do you look for in a partner",
    ("d08", 6): "That makes sense. I teach about 36 hours a week, so my evenings are quiet. When you think about a partner, what matters most?",
    ("d09", 6): "calm is good. mine's about 44, steady. what's important to you with someone",
    ("d10", 6): "That sounds peaceful. I'm about 36 hours, teaching. What do you hope for most in someone close to you?",
    ("d11", 6): "Calm sounds good. Mine are about 55 hours, so it gets busy. What makes someone feel right to you?",
    ("d12", 6): "Ha, love that! My weeks are long shifts, so weekends are for tacos. Big question time! What do you look for in someone?",
    ("d13", 6): "Laughing works on me too. My weeks are steady, about 40 hours of teaching. What do you care about most when you're getting close to someone?",
    ("d14", 6): "That sounds like a good rhythm. My weeks get full, so weekends are where the fun happens. What's at the top of your list in a relationship?",
    ("d15", 6): "fair. mine's steady, about 44 hours. what makes someone right for you",
    ("d16", 6): "That's a nice way to put it. Mine are about 45 hours, also steady. When it comes to a partner, what do you value most?",
    ("d17", 6): "Questions later is fair! I'm around 38 hours, pretty steady. What's your number one thing in a relationship?",
    ("d18", 6): "That's the opposite of me, which is interesting. I'm about 45 hours a week. What feels most important to you in a relationship?",
    ("d19", 6): "Curious later is good! Mine are busy, about 52 hours. What do you look for in someone, deep down?",
    ("d20", 6): "That sounds freeing. I'm at about 45 hours, quite steady. What do you value most when you're getting to know someone?",
    ("d21", 6): "Numbers all week, bread on the side, nice. I'm around 44 hours, with some night shifts. What do you need most from a partner?",
    ("d22", 6): "That sounds like a good reset. I work about 42 hours, steady. What do you hope for most in someone close to you?",
    ("d23", 6): "bike rides sound good. mine's about 50, busy. what do you need from someone",
    ("d24", 6): "Quiet evenings sound nice! I'm about 38 hours, with bike rides on the side. Real question: what makes someone your person?",
    ("d25", 6): "cycling's a good reset. i'm about 48 hours in the kitchen. what's at the top of your list",
    ("d26", 6): "Same, around 38 for me too. Evenings are for bike rides here. Okay, big question: what matters most to you in a partner?",
    ("d27", 6): "fair. my weeks are mostly animals and plants. what matters to you in a person",
    ("d28", 6): "Sunday rides are the best! Mine's about 38 hours, pretty steady. Big question time! What do you look for in someone?",
    ("d29", 6): "That's a lot of hours! Mine's about 38, pretty steady. What's your number one thing in a relationship?",
    ("d30", 6): "same, about 50. busy. what's your must-have in a person",
    ("d31", 6): "makes sense. i'm at about 44, steady. what do you care about most with someone",
    ("d32", 6): "quiet sounds good. mine's about 50, busy. what makes someone right for you",
    ("d33", 6): "Boat and kitchen sounds like a good combo. I'm about 44 hours, with night shifts some weeks. What's most important to you when you're getting close to someone?",
    ("d34", 6): "busy. mine's about 40, steady. what do you look for in a partner",
    ("d35", 6): "worth the wait is a good line. my weeks are mostly animals. what's important to you with someone",
    ("d36", 6): "That's a nice balance. I'm about 40 hours, plus game night on Fridays. What makes someone feel right to you?",
    ("d37", 6): "steady's good. i'm about 35 hours at the bookstore. what do you need from someone",
    ("d38", 6): "busy. i'm about 48 in the kitchen. what matters to you in a person",
    ("d39", 6): "everyone is a lot. my weeks are mostly animals and admin. what's your must-have in a person",
    ("d40", 6): "Same boat, I'm around 52. Weekends are for new places to eat. What do you care about most in a partner?",
    ("d41", 6): "steady's nice. i'm about 35. what's at the top of your list",
    ("d42", 6): "same, about 44. what's important to you with someone",
    # msg 7: what matters to me, in my own voice, asked back
    ("c09", 7): "Kindness and honesty. And both people still growing. I'd love to hear yours.",
    ("c11", 7): "Honesty and stability, and someone curious about the world, the kind who'd ask about a bridge. What's on your list?",
    ("c14", 7): "Ooh, good question. I'd rather talk about that one in person! Your turn though.",
    ("c15", 7): "family, loyalty, kindness. yours",
    ("c17", 7): "Kindness, family, and someone who laughs easily, ideally at my board game trash talk. What would yours be?",
    ("c23", 7): "Ooh, I'd rather answer that one in person! What's yours?",
    ("c27", 7): "loyal people. funny ones. family matters too. you",
    ("c28", 7): "loyalty first, then humor. family's big too. yours",
    ("c29", 7): "Kindness, family, and a good sense of humor. Bread helps too, apparently. And you?",
    ("c31", 7): "Honestly, I'd rather get into that in person! You go first?",
    ("c32", 7): "Curiosity, honesty, stability. In that order, most days. What's on your list?",
    ("c35", 7): "Kindness and family, and humor, always humor. Same question back!",
    ("c36", 7): "honesty, kindness, curiosity. yours",
    ("c38", 7): "Kindness, family, humor. The good kind of trio. What would you say?",
    ("d05", 7): "Honesty, a little adventure, and humor. Someone who'd join an early trail. Your turn!",
    ("d08", 7): "family. loyalty. someone who can make me laugh. you",
    ("d11", 7): "Kindness, growth, and honesty. I'd love to hear yours.",
    ("d12", 7): "Growing together, loyalty, and a lot of laughing. What would yours be?",
    ("d17", 7): "Kindness, stability, and curiosity, in roughly that order. And for you?",
    ("d18", 7): "Ooh, that's one I'd rather talk about in person! What's yours?",
    ("d19", 7): "Kindness first. Then stability, and curiosity. What would you say?",
    ("d20", 7): "Adventure, humor, and some ambition! Your turn!",
    ("d21", 7): "Kindness, mostly. Stability and curiosity after that. And you?",
    ("d24", 7): "Honesty, stability, and family. What matters to you?",
    ("d25", 7): "Humor, adventure, and independence! Same question back!",
    ("d26", 7): "Ooh, I'd rather save that one for in person! You go first?",
    ("d28", 7): "Curiosity, stability, and honesty. Old maps taught me the first one. What about for you?",
    ("d30", 7): "Honestly, I'd rather talk about that one in person. What's on your list?",
    ("d33", 7): "loyalty. growing together. someone funny. you",
    ("d34", 7): "I'd rather talk about that in person, honestly. What do you think matters most?",
    ("d36", 7): "honesty. curiosity. room to be independent. yours",
    ("d37", 7): "Humor, curiosity, and kindness. Game night teaches you a lot about all three. What would you say?",
    ("d38", 7): "That one I'd rather talk about in person. Tell me yours?",
    ("d39", 7): "That one I'd rather talk about in person! Your turn!",
    ("d40", 7): "Curiosity, stability, and honesty. What about for you?",
    ("d42", 7): "Kindness and family. And humor, always. What would yours be?",
    # msg 8: my values, plus the difference worth a talk
    ("c29", 8): "family and humor, and loyalty above both. i like that family and humor made both lists",
    ("d03", 8): "kindness, loyalty, family. and we don't share many hobbies, so lots to show each other",
    ("d20", 8): "Kindness, then stability, then curiosity. We open up at really different speeds, though.",
    ("d25", 8): "family and loyalty, mostly. and humor. i want something long term though, which might not be what you're after",
    ("d34", 8): "loyalty, family, kindness. we open up at pretty different speeds though",
    ("d38", 8): "loyalty and family. humor too. and we open up at different speeds, i think",
    # msg 9
    ("d20", 9): "I really enjoyed this! Honestly, how fast we each open up feels worth a real talk before we plan anything.",
    ("d39", 9): "I'm glad you said that! I had fun. Honestly, what we're each hoping for feels worth a real talk before we plan anything.",
    ("d40", 9): "Good to know. Coffee at Paper Lantern Tea House, Saturday at 2:00? Nothing big.",
    # msg 10: open to it, never a promise, each in their own words
    ("c23", 10): "sure, maybe. let me see what the kitchen schedule says. what we're each hoping for is a better talk in person",
    ("c28", 10): "That sounds nice! I'll check my shifts and get back to you. I'll try not to bring bread. No promises.",
    ("c30", 10): "Ooh, I like that! Let me see if my shifts allow it 😊",
    ("c35", 10): "okay. give me a day to sort out my week. and i'd like to talk about what we're each hoping for in person",
    ("c36", 10): "No pressure, I like that. I'll check my shifts first. I'd like to talk about what we're each hoping for in person too.",
    ("c37", 10): "Ha, sounds good! Let me peek at my calendar. My competitive side is warning you now.",
    ("c38", 10): "That could be nice. I'll see what my week looks like. The old map stays home.",
    ("c39", 10): "I'd like that! Let me figure out my week first 😊",
    ("d05", 10): "That could be really nice. I'll look at my calendar. I'd like to talk about how different our weeks are in person.",
    ("d06", 10): "I'd enjoy that. Let me see how Thursday looks. I'd like to talk about what we're each hoping for in person.",
    ("d07", 10): "could be good. depends on work. how different our weeks are is a better talk in person",
    ("d09", 10): "maybe. i'll check thursday. and i'd rather talk about what we're each hoping for in person",
    ("d10", 10): "I'd enjoy that. Let me look at my calendar and I'll let you know.",
    ("d12", 10): "That could be fun! Shifts permitting, maybe. I'd like to talk about what we're each hoping for in person.",
    ("d13", 10): "That sounds good. Let me see if Thursday's free. And what we're each hoping for feels like a talk for in person.",
    ("d14", 10): "Oh, I'd like that. Let me figure out my week. What we're each hoping for feels like an in-person talk.",
    ("d16", 10): "That would be nice. I'll look at my week and get back to you.",
    ("d21", 10): "Ooh, nice! I'll check my shifts and get back to you.",
    ("d22", 10): "That could be nice. Let me look at my calendar first.",
    ("d23", 10): "sounds nice. depends on the week",
    ("d24", 10): "Totally agree! I'm glad you said it. Had fun with this.",
    ("d28", 10): "Yeah, that's fair! I like that you said it. Fun chat 🚴",
    ("d30", 10): "maybe. depends how the week goes",
    ("d31", 10): "could work. i'll see what thursday looks like",
    ("d34", 10): "maybe. i'll check thursday. how fast we each open up is a better talk in person",
    ("d35", 10): "maybe. let me see if i'm free",
    ("d36", 10): "That'd be nice. Let me see how my week shapes up. What we're each hoping for is worth talking about in person.",
    ("d37", 10): "could be nice. i'll see how thursday goes",
    ("d38", 10): "maybe. kitchen schedule first. how fast we each open up seems like an in-person talk",
    ("d40", 10): "Ooh, I like it! Let me look at my calendar and I'll let you know.",
    ("d41", 10): "maybe. need to look at my week. what we're each hoping for is a better talk in person",
    ("d42", 10): "maybe. i'll see what my week does",
}


def main():
    done = set()
    for name in sorted(f for f in os.listdir(DATA) if f.startswith("humanized_batch") and f.endswith(".json")):
        path = os.path.join(DATA, name)
        with open(path) as f:
            chats = json.load(f)
        for c in chats:
            for i in range(10):
                key = (c["id"], i + 1)
                if key in REVISED:
                    m = c["messages"][i]
                    if isinstance(m, dict):
                        m["text"] = REVISED[key]
                    else:
                        c["messages"][i] = REVISED[key]
                    done.add(key)
        with open(path, "w") as f:
            json.dump(chats, f, ensure_ascii=False, indent=1)
    missing = set(REVISED) - done
    assert not missing, missing
    print(f"revised {len(done)} messages for variety")


if __name__ == "__main__":
    main()
