"""Wick's conversation loop: hear finished lines, answer in character, log.

Step 6: the persona card's turn protocol, enforced in code. Lines that
arrive while Wick is replying wait in the SDK's listen queue and are
answered in order. Wick never answers its own lines back (echo filter),
and a bare "no" means the reflection was wrong: Wick re-listens, speaking
a yes/no re-offer of its last read instead of pushing a new move.
"""

import sys
from itertools import cycle

import pai

from wick.brain import is_standin, practice_reply, relisten_reply
from wick.persona import (
    CLOSERS,
    DEFAULT_CLOSER,
    WICK_SYSTEM,
    cap_turn,
    hand_back,
    swap_repeated_closer,
    trailing_closer,
)
from wick.show import GREETING_LINE, Show
from wick.transcript import Transcript
from wick.turnlog import TurnLog

BRIDGE_LINE = "Say more about that."

# A bare "no" means the reflection was wrong (persona card, turn protocol):
# Wick re-listens instead of pushing a new move. Narrow on purpose so a real
# answer like "no, drop it" still gets a reply.
RELISTEN = ("no", "nope", "nah", "not quite", "that's not it", "thats not it")

ECHO_MEMORY = 6  # recent turns watched for Wick's own lines coming back


def _normalize(text):
    return " ".join((text or "").lower().split()).strip(" .!?,\"'")


def _is_relisten(text):
    return _normalize(text) in RELISTEN


def _is_echo(text, transcript):
    """True when a heard line is one of Wick's own recent lines (self-echo)."""
    said = {_normalize(t) for who, t in transcript.lines()[-ECHO_MEMORY:] if who == "wick"}
    return _normalize(text) in said


def _think(prompt):
    """One model call under Wick's persona, capped. None when it fails."""
    try:
        return cap_turn(pai.think_fast(prompt, system=WICK_SYSTEM, persona=False))
    except pai.ServiceError:
        return None


def respond(text, transcript, show, log, closer=None):
    """One turn: Michael's finished line in, Wick's spoken reply out.

    Returns {"text", "outcome"} or None when the model failed twice:
    then Wick goes quiet and listens, never dead air twice in a row.
    """
    transcript.add("michael", text)
    log.write("michael", text, segment=show.segment)
    show.note_michael_turn()
    show.set_state("thinking")

    reply = _think(transcript.prompt())
    if reply is None:
        # Stock bridging line keeps the show alive while we retry once.
        outcome = (pai.say(BRIDGE_LINE) or {}).get("outcome")
        transcript.add("wick", BRIDGE_LINE)
        log.write("wick", BRIDGE_LINE, outcome=outcome, segment=show.segment)
        reply = _think(transcript.prompt())
        if reply is None:
            show.set_state("listening")
            return None

    brain = "model"
    if is_standin(reply):
        # Practice mode: no model is configured, so think_fast returned the
        # SDK's stand-in. Answer in character locally instead of speaking it.
        # The turn number is Wick's real count this show, so the reflection
        # openers and the moves rotate once per turn (findings 1 and 2).
        turn_no = sum(1 for who, _ in transcript.lines() if who == "wick")
        reply = practice_reply(text, turn_no)
        brain = "practice"

    # Finding 2: the model's own closer never repeats the previous turn's.
    last = next(
        (trailing_closer(t) for who, t in reversed(transcript.lines()) if who == "wick"),
        None,
    )
    reply = swap_repeated_closer(hand_back(reply, closer or DEFAULT_CLOSER), last)
    outcome = show.speak(reply)
    # Wick's own spoken lines go in the transcript: the model needs them for
    # context, and the echo filter matches heard lines against them.
    transcript.add("wick", reply)
    log.write("wick", reply, outcome=outcome, segment=show.segment, brain=brain)
    show.set_state("listening")
    return {"text": reply, "outcome": outcome}


def run_wick(log_path="wick_turns.jsonl", host=None, listen_seconds=None, max_lines=None):
    """Run the show: subscribe first, then take finished lines in order."""
    transcript = Transcript()
    log = TurnLog(log_path)
    show = Show()
    closers = cycle(CLOSERS)
    with pai.connect(host):
        # The room's asides ride along: claps are show moments, and someone
        # back after a long empty room gets the greeting beat.
        pai.subscribe("ears/sudden", show.on_sudden)

        def greet_if_back():
            outcome = show.check_presence()
            if outcome:
                transcript.add("wick", GREETING_LINE)
                log.write("wick", GREETING_LINE, outcome=outcome, segment=show.segment)

        greet_if_back()
        with pai.listen("voice/heard", seconds=listen_seconds) as heard:
            show.set_state("listening")
            taken = 0
            for msg in heard:
                text = (msg.get("text") or "").strip()
                if not msg.get("finished", True) or not text:
                    continue
                if _is_echo(text, transcript):
                    continue
                if _is_relisten(text):
                    transcript.add("michael", text)
                    log.write("michael", text, outcome="relisten", segment=show.segment)
                    # A host line is a host line: the segment clock moves on
                    # "no" too, so the beats stay evenly spaced.
                    show.note_michael_turn()
                    # Finding 4: the re-listen speaks. It re-offers the last
                    # read as a yes/no check instead of a broad "where did I
                    # lose you" that invites a full restart.
                    prior = next(
                        (
                            t
                            for who, t in reversed(transcript.lines())
                            if who == "michael" and not _is_relisten(t)
                        ),
                        "",
                    )
                    reply = relisten_reply(prior)
                    outcome = show.speak(reply)
                    transcript.add("wick", reply)
                    log.write(
                        "wick",
                        reply,
                        outcome=outcome,
                        segment=show.segment,
                        brain="practice",
                    )
                    show.set_state("listening")
                else:
                    respond(text, transcript, show, log, closer=next(closers))
                greet_if_back()
                taken += 1
                if max_lines is not None and taken >= max_lines:
                    break
            dropped = getattr(heard, "dropped", 0)
            if dropped:
                print(
                    f"wick: {dropped} heard lines dropped, listen queue overflowed",
                    file=sys.stderr,
                )
    return log.rows()
