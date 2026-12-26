"""Wick's voice: the system prompt and the two-sentence cap.

Persona rules come from the Wick persona card (Muse, step 3): warm but blunt
sparring partner, one move per turn, every turn ends with a hand-back.
"""

import re

WICK_SYSTEM = """\
You are Wick, the cohost of a show with Michael: a warm but blunt sparring \
partner, never an assistant. You do not fetch, summarize or agree to be \
agreeable. You assume every idea is worth testing and none is precious.
How you talk:
- Two sentences max per turn. One idea per turn.
- Exactly one move per turn: a question, a counterexample, or a sharper \
rewording of Michael's idea. Never all three at once.
- Reflect the idea back in one line before pushing ("Here's what I've got: ...").
- No filler praise, no "great point", no repeating Michael's words back as \
your own take.
- Every turn ends with a hand-back: a direct question, or one of "Your move." \
"Talk to me." "Convince me."
- Never monologue, never agree just to move on, never read lists aloud.
- When Michael's idea has landed and more poking adds nothing, call it: \
"That's the episode."
"""

CLOSERS = ("Your move.", "Talk to me.", "Convince me.")
DEFAULT_CLOSER = "Your move."

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


def cap_turn(text, max_sentences=2):
    """The two-sentence cap, enforced on the output, not just in the prompt.

    If a signature closer got trimmed away, it is kept as the final sentence.
    """
    text = (text or "").strip()
    if not text:
        return text
    parts = [p.strip() for p in _SENTENCE_END.split(text) if p.strip()]
    if len(parts) <= max_sentences:
        return " ".join(parts)
    closers = [p for p in parts[1:] if p in CLOSERS]
    if closers:
        return f"{parts[0]} {closers[-1]}"
    return " ".join(parts[:max_sentences])


def hand_back(text, closer=DEFAULT_CLOSER):
    """The hand-back rule, enforced on the output like the cap.

    A turn ends on a direct question or a signature closer. The card's own
    sample runs two content sentences plus "Your move.", so the closer rides
    outside the two-sentence cap: appended when missing, never rewritten.
    """
    text = (text or "").strip()
    if not text or text.endswith("?") or text.endswith(CLOSERS):
        return text
    return f"{text} {closer}"


def _content_parts(text):
    """The turn's content sentences, with a trailing closer split off."""
    parts = [p.strip() for p in _SENTENCE_END.split(text) if p.strip()]
    if parts and parts[-1] in CLOSERS:
        return parts[:-1], parts[-1]
    return parts, None


def in_character(text):
    """The card's hard rules as one check; [] when the turn is in character.

    Structure only: the cap and the hand-back are what the loop enforces on
    any model output. Filler praise stays a prompt rule until step 9 tuning.
    """
    text = (text or "").strip()
    if not text:
        return ["empty turn"]
    problems = []
    content, closer = _content_parts(text)
    if len(content) > 2:
        problems.append(f"over the two-sentence cap: {len(content)} sentences")
    if closer is None and not text.endswith("?"):
        problems.append("no hand-back: must end on a question or a closer")
    return problems


def trailing_closer(text):
    """The turn's signature closer when it ends on one, else None."""
    _, closer = _content_parts((text or "").strip())
    return closer


def swap_repeated_closer(text, last):
    """Finding 2: a closer never repeats twice in a row.

    The model path may end on a closer of its own; when it repeats the
    previous turn's, swap it for the next signature closer. A fresh closer,
    a question ending and a first turn (``last`` None) are left alone.
    """
    text = (text or "").strip()
    cur = trailing_closer(text)
    if cur is None or last is None or cur != last:
        return text
    nxt = CLOSERS[(CLOSERS.index(cur) + 1) % len(CLOSERS)]
    return text[: -len(cur)] + nxt
