"""The scripted host lines for the step-6 check: Wick answers each in character.

Lines come from the persona card's sample exchange (Muse, step 3), plus a
reflection rejection and a build-or-kill nudge, so one run exercises the
whole turn protocol: capture, reflect, push, hand-back, re-listen.
"""

SCRIPTED_HOST_LINES = (
    "I want Lamp to be my podcast cohost.",
    "It's always there. Middle of the night, idea shows up, we record.",
    "So it's a show for night-owl founders who think out loud at 3 a.m.",
    "no",
    "OK, build or kill: ship it as a hackathon demo?",
)

# The full five-beat segment (persona card, Muse step 3), one host line per
# row, for the step-8 mock run: cold open, the idea, the poke, build or
# kill, one takeaway. The bare "no" sits in the poke beat: a wrong
# reflection gets re-listened mid-segment, not just in the short check.
SEGMENT_SCRIPT = (
    # cold open
    "I want Lamp to be my podcast cohost.",
    # the idea: Michael pitches
    "It's always there. Middle of the night, idea shows up, we record.",
    "So it's a show for night-owl founders who think out loud at 3 a.m.",
    # the poke
    "Strongest part is zero friction. Weakest is who needs this at 3 a.m.?",
    "no",
    "The lamp hears the idea, we record it raw, nothing stands in the way.",
    # build or kill
    "OK, build or kill: ship it as a hackathon demo?",
    "Build. Demo first, audience later.",
    # one takeaway
    "Takeaway: the lamp wins when the idea shows up at 3 a.m.",
    "That's the episode, Wick. What's the hook for next time?",
)
