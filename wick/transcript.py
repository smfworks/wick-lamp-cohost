"""The rolling episode transcript: the last N turns, fed to every reply."""

from collections import deque

WHO_TO_NAME = {"michael": "Michael", "wick": "Wick"}


class Transcript:
    def __init__(self, max_turns=12):
        self._turns = deque(maxlen=max_turns)

    def add(self, who, text):
        self._turns.append((who, text))

    def lines(self):
        return list(self._turns)

    def prompt(self):
        """The user prompt for the next ``think_fast`` call."""
        if not self._turns:
            return "Michael hasn't said anything yet. Wait for his first line."
        so_far = "\n".join(
            f"{WHO_TO_NAME.get(who, who)}: {text}" for who, text in self._turns
        )
        return (
            "You are mid-episode. Here is the conversation so far:\n"
            f"{so_far}\n\n"
            "Give Wick's next turn: at most two sentences, one move "
            "(question, counterexample, or sharper rewording), ending with "
            "a hand-back to Michael."
        )
