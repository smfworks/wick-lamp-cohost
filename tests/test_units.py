"""Unit checks that need no lamp and no bridge."""

import pytest

from wick.persona import (
    CLOSERS,
    cap_turn,
    hand_back,
    in_character,
    swap_repeated_closer,
    trailing_closer,
)
from wick.show import SEGMENTS, Show
from wick.transcript import Transcript
from wick.turnlog import TurnLog


def test_cap_turn_keeps_two_sentences():
    two = "Here's what I've got: zero setup friction. Who is this for at 3 a.m.?"
    assert cap_turn(two) == two


def test_cap_turn_trims_to_two():
    three = "One. Two. Three."
    assert cap_turn(three) == "One. Two."


def test_cap_turn_keeps_a_trimmed_closer():
    three = "Strongest part: zero friction. Weakest: the audience. Your move."
    assert cap_turn(three) == "Strongest part: zero friction. Your move."
    assert cap_turn(three).endswith(CLOSERS)


def test_cap_turn_handles_empty_and_blanks():
    assert cap_turn("") == ""
    assert cap_turn(None) == ""
    assert cap_turn("   ") == ""


def test_hand_back_appends_a_closer_when_the_model_left_it_off():
    assert (
        hand_back("Strongest part: zero setup friction.")
        == "Strongest part: zero setup friction. Your move."
    )


def test_hand_back_leaves_a_question_and_a_closer_alone():
    question = "Who is this show for at 3 a.m.?"
    assert hand_back(question) == question
    closer = "Strongest part: zero friction. Convince me."
    assert hand_back(closer) == closer


def test_in_character_passes_turns_that_obey_the_card():
    assert in_character("Here's what I've got: zero friction. Who is this for at 3 a.m.?") == []
    assert in_character("Strongest part: zero friction. Your move.") == []


def test_in_character_flags_the_hard_rules():
    assert in_character("")
    assert in_character("One. Two. Three.")  # over the cap
    assert in_character("A flat statement with no hand-back.")


def test_transcript_prompt_carries_the_lines_and_caps_length():
    t = Transcript(max_turns=3)
    for n in range(5):
        t.add("michael", f"line {n}")
    prompt = t.prompt()
    assert "line 4" in prompt and "line 2" in prompt
    assert "line 1" not in prompt and "line 0" not in prompt
    assert "Michael: line 4" in prompt


def test_transcript_prompt_when_empty():
    assert "hasn't said anything" in Transcript().prompt()


def test_turnlog_roundtrip(tmp_path):
    log = TurnLog(tmp_path / "turns.jsonl")
    log.write("michael", "hello there", segment="cold open")
    log.write("wick", "Your move.", outcome="spoken", segment="cold open")
    rows = log.rows()
    assert [r["who"] for r in rows] == ["michael", "wick"]
    assert rows[1]["outcome"] == "spoken"
    assert rows[0]["segment"] == "cold open"
    assert log.count == 2


def test_turnlog_rows_on_a_missing_file(tmp_path):
    assert TurnLog(tmp_path / "nope.jsonl").rows() == []


def test_show_rejects_unknown_state_and_segment():
    show = Show()
    with pytest.raises(ValueError):
        show.set_state("dancing")
    with pytest.raises(ValueError):
        show.set_segment("q&a")


def test_show_survives_a_refusing_ring():
    # No lamp, no bridge: the light call raises NotConnected (a LampError),
    # and the show must go on rather than crash.
    show = Show()
    assert show.set_state("listening") is False
    assert show.state == "listening"
    assert show.segment in SEGMENTS


def test_finding2_trailing_closer_spots_only_real_closers():
    assert trailing_closer("Build. Convince me.") == "Convince me."
    assert trailing_closer("Who is this for?") is None
    assert trailing_closer("Your move, champ.") is None
    assert trailing_closer("") is None


def test_finding2_a_repeated_closer_gets_swapped():
    swapped = swap_repeated_closer("Build. Convince me.", "Convince me.")
    assert swapped.endswith(("Your move.", "Talk to me."))
    assert swapped != "Build. Convince me."


def test_finding2_a_fresh_closer_is_left_alone():
    assert swap_repeated_closer("Build. Your move.", "Convince me.") == "Build. Your move."
    assert swap_repeated_closer("Who is this for?", "Your move.") == "Who is this for?"
    assert swap_repeated_closer("Build. Your move.", None) == "Build. Your move."


def test_finding2_no_closer_ever_repeats_twice_in_a_row():
    last = None
    for _ in range(6):
        reply = swap_repeated_closer(hand_back("Build.", CLOSERS[0]), last)
        cur = trailing_closer(reply)
        assert cur != last or cur is None
        last = cur
