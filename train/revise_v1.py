#!/usr/bin/env python3
"""v2 revision of the 39 v1 humanized chats (originals kept in train/data/v1/).

  python3 train/revise_v1.py      # rewrites train/data/humanized_batch1-4.json in place, from train/data/v1/

Why: the product changed. Twins no longer accept invites for their person (message 10 sounds open but never
commits), chats with a real difference and a modest fit end with "worth a real talk first" instead of an
invite (messages 9-10), and a skipped topic is "I'd rather talk about that in person" instead of vague filler
(Nadia never shared her values). Every other message is unchanged.
"""
import json
import os

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")

# (chat id, message number 1-10) -> new text
REVISED = {
    # Nadia skipped values: in person, not vague
    ("c13", 8): "Honestly, that one's easier in person! And I should say, I'm more of a see-where-it-goes person right now. Is that okay?",
    ("c14", 7): "Ooh, good question. I'd rather talk about that one in person! What about you?",
    ("c15", 8): "That one I'd rather save for in person! And I should say, I'm more see-where-it-goes than long-term right now.",
    ("c19", 8): "I'd rather get into mine in person, honestly! I know I open up way faster than you, so I'll try not to rush you.",
    ("c20", 7): "Hmm, that's one I'd rather talk about in person! What's on yours?",
    ("c21", 8): "Mine's more of an in-person conversation! But I know I open up faster than you, and I'm happy to go at your pace.",
    ("c22", 8): "That one's better in person, honestly! And I'm more see-where-it-goes than long-term right now, just so you know.",
    ("c23", 7): "Ooh, I'd rather answer that one in person! What about you?",
    ("c24", 8): "I'd rather talk about that in person! And to be upfront, I'm more see-where-it-goes than long-term.",
    ("c31", 7): "Honestly, I'd rather get into that in person! What about you?",
    ("c32", 8): "That one I'd rather talk about in person! And our weeks are pretty different, so I hope you still get time for fun.",
    ("c33", 7): "I'd rather save that one for in person, honestly! What's on yours?",
    # "not yet" endings: a real difference, a modest fit, so no invite yet
    ("c13", 9): "glad you said it. i've liked this. what we're each hoping for feels worth a real talk before we plan anything",
    ("c13", 10): "Totally fair, and I'm glad you said it! This was really fun.",
    ("c14", 9): "I appreciate that! This was fun. Honestly, what we're each hoping for feels worth a real talk before we make any plans.",
    ("c14", 10): "agreed. better to say it now. this was nice",
    ("c15", 9): "thanks for being straight with me. i liked this. what we're each hoping for is worth a real talk before any plans",
    ("c15", 10): "That's fair! I'm glad we're both honest about it. This was fun!",
    ("c19", 9): "Thank you, that's kind. I've enjoyed this. I think how fast we each open up is worth a real conversation before we make plans.",
    ("c19", 10): "That's fair, and I really like that you said it! This was really nice.",
    ("c20", 9): "I can do patient! I've liked this a lot. Honestly, how fast we each open up feels worth a real talk before we plan anything.",
    ("c20", 10): "I agree, and I appreciate you saying it so kindly. This was a good conversation.",
    ("c21", 9): "Thank you for saying that. I've enjoyed this. How fast we each open up feels worth talking about properly before any plans.",
    ("c21", 10): "Agreed! Honest is good. This was really nice!",
    ("c25", 9): "appreciated. i liked this. how fast we each open up seems worth a real talk before we plan anything",
    ("c25", 10): "Totally fair! I'm glad you said it. This was fun!",
    ("c26", 9): "I can be patient! This was fun. Honestly, how fast we each open up feels worth a real talk before we make plans.",
    ("c26", 10): "fair. good to say it out loud. this was nice",
    ("c27", 9): "you're not. i liked this. but how fast we each open up is worth a real talk before any plans",
    ("c27", 10): "That's fair, and I like that you said it! This was really fun 😄",
    ("c31", 9): "Thanks for saying that! I've liked this. Honestly, how different our weeks are feels worth a real talk before we plan anything.",
    ("c31", 10): "Agreed, I'm glad you brought it up. This was a really nice chat.",
    ("c32", 9): "I make time for the good stuff. I've enjoyed this. Still, how different our weeks are feels worth a real conversation before we make plans.",
    ("c32", 10): "That's fair! Honest is good. This was fun!",
    ("c33", 9): "Totally! I've liked this. I think how different our weeks are is worth a real talk before we make plans.",
    ("c33", 10): "I think so too, and I'm glad you said it. This was a nice chat.",
    # message 10: open to the idea, never a commitment (the person decides)
    ("c01", 10): "could work. let me check my week. what we're each hoping for feels like an in-person talk",
    ("c02", 10): "Friends first works for me. Thursday might work, let me check my week. I'd like to talk about what we're each hoping for in person.",
    ("c03", 10): "maybe. let me look at my week. i'd rather talk about what we're each hoping for in person anyway",
    ("c04", 10): "sounds good. let me look at my week. i'll try to say more than three words at a time",
    ("c05", 10): "That sounds nice. Let me look at my week first. I'm glad you said hello.",
    ("c06", 10): "could work. let me check my week",
    ("c07", 10): "could work. let me check my week. i'll try not to critique the pastries",
    ("c08", 10): "I'd like that. Let me check my week first. Thank you for making this feel easy.",
    ("c09", 10): "maybe. let me look at my week. i'm usually the quiet one by the window",
    ("c10", 10): "That could be really nice. Let me check my week. I'll keep the bridge facts to a reasonable number. Mostly.",
    ("c11", 10): "That sounds good. Let me look at my week, and I'll let you know.",
    ("c12", 10): "I'd like that. Let me check my week first. Zero maps, I swear.",
    ("c16", 10): "That sounds nice! Let me look at my week. Fair warning, bread may be involved.",
    ("c17", 10): "i'll risk it. let me check my week",
    ("c18", 10): "That sounds really nice. Let me check my week and I'll get back to you!",
    ("c22", 10): "Sounds great! Let me check my week. I'd love to talk about what we're each hoping for in person ☕",
    ("c23", 10): "sure, maybe. let me check my week. what we're each hoping for is a better talk in person",
    ("c24", 10): "That could be fun! Let me look at my week. And I'd like to talk about what we're each hoping for in person!",
    ("c28", 10): "That sounds nice! Let me check my week. I'll try not to bring bread. No promises.",
    ("c29", 10): "maybe. let me look at my week. i do have an appetite for bread",
    ("c30", 10): "Ooh, I like that! Let me look at my week 😊",
    ("c34", 10): "That's okay with me. Friends first sounds nice. Let me check my week, and I'd like to talk about what we're each hoping for in person.",
    ("c35", 10): "okay. let me look at my week. and i'd like to talk about what we're each hoping for in person",
    ("c36", 10): "No pressure, I like that. Let me check my week. I'd like to talk about what we're each hoping for in person too.",
    ("c37", 10): "Ha, sounds good! Let me check my week. My competitive side is warning you now.",
    ("c38", 10): "That could be nice. Let me look at my week. The old map stays home.",
    ("c39", 10): "I'd like that! Let me look at my week 😊",
}


def main():
    done = set()
    for n in range(1, 5):
        name = f"humanized_batch{n}.json"
        chats = json.load(open(os.path.join(DATA, "v1", name)))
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
        with open(os.path.join(DATA, name), "w") as f:
            json.dump(chats, f, ensure_ascii=False, indent=1)
    missing = set(REVISED) - done
    assert not missing, missing
    print(f"revised {len(done)} messages in 39 v1 chats")


if __name__ == "__main__":
    main()
