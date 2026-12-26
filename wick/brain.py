"""Wick's practice brain: in-character replies when no model is configured.

On the simulated lamp (and any practice run without a model or relay),
``pai.think_fast`` returns one fixed stand-in line no matter what it is
asked. Speaking that aloud would break the persona, so the loop swaps it
for a reply composed here that obeys the persona card's shape: a one-line
reflection, then one move (question, counterexample, or sharper rewording).
The hand-back closer is added by the loop, as for any reply.

A real model's answer never reaches this brain: only the SDK's stand-in
line triggers it, and that marker is the SDK's own wording.
"""

import re

# The SDK's stand-in answer, verbatim apart from case:
# "This is a stand-in answer: no model runs on the simulated robot."
STANDIN_MARK = "stand-in answer"

# One move per turn, rotating so consecutive turns never repeat (persona
# card: exactly one of question / counterexample / sharper rewording).
MOVES = (
    "Who is this for the moment the novelty wears off?",
    "Every always-on assistant ended up ignored inside a month; why does this escape that?",
    "So it's not a gadget, it's a standing appointment; is that the pitch?",
)

# The reflection opener (mock finding 1): the card's stock line opens the
# first two rounds, then the openers rotate, so the formula never becomes
# a tic. Each opener carries its own colon so the reply keeps the card's
# "reflect in one line, then push" shape.
REFLECTION_STOCK = "Here's what I've got:"
REFLECTION_OPENERS = (
    "So the read:",
    "Playing it back:",
    "What I hear:",
    "In my words:",
    "The short version:",
    "Your idea, as I hold it:",
)

_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")


def is_standin(text):
    """True when a think_fast reply is the SDK's stand-in, not a model's."""
    return STANDIN_MARK in (text or "").lower()


def _piece(piece):
    """Drop a piece's sentence-end punctuation, keeping dots in 'a.m.'.

    A question or exclamation mark always goes, even after an abbreviation
    ("3 a.m.?" becomes "3 a.m."): the move that follows carries the
    sentence end, so the reflection and the push stay separate sentences
    under any reading (mock finding 3).
    """
    if len(piece) >= 2 and piece[-1] in ".!?":
        if piece[-1] in "!?" or piece[-2] != ".":
            return piece[:-1]
    return piece


def _core(line):
    """Michael's line as one clause, for the reflection.

    Sentence breaks become '; ' so a multi-sentence line still fits the
    two-sentence cap once the move is added. '3 a.m.' keeps its dots.
    """
    text = " ".join((line or "").split()).strip()
    if not text:
        return "an idea"
    pieces = [p.strip() for p in _SENTENCE_SPLIT.split(text) if p.strip()]
    return "; ".join(_piece(p) for p in pieces)


def practice_reply(line, turn_no=0):
    """An in-character practice reply: reflection, then one rotating move.

    ``turn_no`` is Wick's real turn count this show. The stock opener covers
    the first two rounds only (finding 1), then REFLECTION_OPENERS rotate;
    the move keeps rotating so consecutive turns never repeat.
    """
    if turn_no < 2:
        opener = REFLECTION_STOCK
    else:
        opener = REFLECTION_OPENERS[(turn_no - 2) % len(REFLECTION_OPENERS)]
    move = MOVES[turn_no % len(MOVES)]
    core = _core(line)
    dot = "" if core.endswith((".", "!", "?")) else "."
    return f"{opener} {core}{dot} {move}"


def relisten_reply(line):
    """The re-listen turn (finding 4): re-offer the read as a yes/no check.

    A bare "no" means the reflection was wrong. Re-asking "Where did I lose
    you?" invites a full restart; re-offering the same read lets Michael
    confirm or correct it in one word.
    """
    read = _core(line).rstrip("?!").strip()
    dot = "" if read.endswith(".") else "."
    return f"Then I heard it wrong: {read}{dot} Yes or no?"
