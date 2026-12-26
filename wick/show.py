"""The show state machine: light, gestures, presence and segments.

States: idle -> listening -> thinking -> speaking. Step 7 wires the body
and the room in: a gesture rides alongside every spoken reply, a clap is
a show moment, someone coming back after a long empty room gets a
greeting, and the segment follows the transcript, not the model.
"""

import pai

LIGHT_BY_STATE = {
    "listening": ("warm", 2),
    "thinking": ("yellow", 3),
    "speaking": ("orange", 3),
}

SEGMENTS = ("cold open", "the idea", "the poke", "build or kill", "one takeaway")

# One move per turn, in body terms: a nod rides with every spoken reply.
SPEAKING_GESTURE = "nod"
# A clap is applause: Wick takes it with a laugh instead of talking over it.
SUDDEN_GESTURE = "laugh"
# Someone back after a long empty room gets the greeting beat.
GREETING_GESTURE = "greeting"
GREETING_LINE = "You're back. Talk to me."
# The room counts as empty long after this many seconds with nobody in it.
AWAY_AFTER_S = 60
# Simple transcript rule: every second host line moves the show on.
TURNS_PER_SEGMENT = 2


class Show:
    def __init__(self):
        self.state = "idle"
        self.segment = SEGMENTS[0]
        self._michael_turns = 0
        self._away_long = False

    def set_state(self, state):
        """Move the state machine and borrow the ring to match.

        Returns True when the light took the request. A busy or refusing
        ring never stops the show: the rules say report it and go on.
        """
        if state not in LIGHT_BY_STATE:
            raise ValueError(f"unknown state: {state}")
        self.state = state
        colour, level = LIGHT_BY_STATE[state]
        try:
            pai.light(colour, level, seconds=10, wait=False)
            return True
        except pai.LampError:
            return False

    def gesture(self, name):
        """Fire a gesture without waiting for it; False when the body refuses."""
        try:
            pai.gesture(name, wait=False)
            return True
        except pai.LampError:
            return False

    def speak(self, text):
        """The speaking beat: gesture and light with the words, not after.

        Returns the say outcome (spoken/dropped/refused/None). A refused
        gesture or ring never stops the words.
        """
        self.set_state("speaking")
        self.gesture(SPEAKING_GESTURE)
        return (pai.say(text) or {}).get("outcome")

    def on_sudden(self, msg):
        """A short loud sound (a clap) is a show moment: Wick laughs."""
        if not isinstance(msg, dict) or not msg.get("short"):
            return False
        return self.gesture(SUDDEN_GESTURE)

    def check_presence(self):
        """Greeting beat when someone returns after a long empty room.

        Returns the greeting's say outcome, or None when there is nothing
        to greet. Reads the room's kept presence snapshot, so it is safe
        to call as often as a turn.
        """
        try:
            snap = pai.latest("room/presence")
        except pai.LampError:
            return None
        if not isinstance(snap, dict):
            return None
        was_away, self._away_long = self._away_long, False
        if snap.get("someone") is False:
            self._away_long = (snap.get("nobody_s") or 0) > AWAY_AFTER_S
            return None
        if not snap.get("someone") or not was_away:
            return None
        self.gesture(GREETING_GESTURE)
        return (pai.say(GREETING_LINE) or {}).get("outcome")

    def note_michael_turn(self):
        """Segment by transcript rule: every second host line, next segment."""
        self._michael_turns += 1
        idx = min(self._michael_turns // TURNS_PER_SEGMENT, len(SEGMENTS) - 1)
        self.segment = SEGMENTS[idx]

    def set_segment(self, name):
        if name not in SEGMENTS:
            raise ValueError(f"unknown segment: {name}")
        self.segment = name
