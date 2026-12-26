"""The practice brain: stand-in detection and in-character practice replies."""

from wick.brain import (
    MOVES,
    REFLECTION_OPENERS,
    REFLECTION_STOCK,
    is_standin,
    practice_reply,
    relisten_reply,
)
from wick.persona import DEFAULT_CLOSER, hand_back, in_character
from wick.script import SCRIPTED_HOST_LINES

STANDIN = "This is a stand-in answer: no model runs on the simulated robot."


def test_is_standin_spots_the_sdk_line_and_nothing_else():
    assert is_standin(STANDIN)
    assert is_standin(f"  {STANDIN} ")
    assert not is_standin("Strongest part: zero friction. Your move.")
    assert not is_standin("")
    assert not is_standin(None)


def test_practice_replies_to_every_scripted_line_in_character():
    for n, line in enumerate(SCRIPTED_HOST_LINES):
        if line in ("no", "nope", "nah"):
            continue  # a bare no re-listens, it never reaches a reply
        reply = hand_back(practice_reply(line, n), DEFAULT_CLOSER)
        assert in_character(reply) == [], reply


def test_practice_reply_reflects_before_pushing():
    reply = practice_reply("I want Lamp to be my podcast cohost.", 0)
    assert reply.startswith("Here's what I've got: I want Lamp")


def test_multi_sentence_lines_fit_under_the_cap():
    reply = practice_reply(
        "It's always there. Middle of the night, idea shows up, we record.", 1
    )
    # Sentence breaks become '; ', so reflection + move stays two sentences.
    assert reply.startswith("Here's what I've got: It's always there; Middle")
    assert in_character(hand_back(reply, DEFAULT_CLOSER)) == []


def test_abbreviations_keep_their_dots():
    reply = practice_reply(
        "So it's a show for founders who think out loud at 3 a.m.", 2
    )
    assert "3 a.m." in reply
    assert "a.m.." not in reply


def test_practice_replies_rotate_moves_so_turns_differ():
    line = "Ship it as a hackathon demo?"
    first = practice_reply(line, 0)
    assert practice_reply(line, 1) != first
    assert practice_reply(line, 0) == first  # deterministic
    assert len(MOVES) == 3


# --- Step-9 tuning: the four findings from the mock segment ---


def test_finding1_stock_opener_only_for_the_first_two_rounds():
    line = "I want Lamp to be my podcast cohost."
    assert practice_reply(line, 0).startswith(REFLECTION_STOCK)
    assert practice_reply(line, 1).startswith(REFLECTION_STOCK)
    assert not practice_reply(line, 2).startswith(REFLECTION_STOCK)
    assert not practice_reply(line, 5).startswith(REFLECTION_STOCK)


def test_finding1_openers_rotate_so_turns_differ():
    line = "I want Lamp to be my podcast cohost."
    later = [practice_reply(line, n).split(":")[0] for n in range(2, 8)]
    assert len(set(later)) == len(REFLECTION_OPENERS)
    assert all(opener for opener in REFLECTION_OPENERS)


def test_finding1_formula_rate_over_a_segment_stays_under_half():
    line = "I want Lamp to be my podcast cohost."
    replies = [practice_reply(line, n) for n in range(10)]
    stock = sum(1 for r in replies if r.startswith(REFLECTION_STOCK))
    assert stock * 2 <= len(replies), f"stock opener on {stock} of {len(replies)}"


def test_finding1_moves_never_repeat_back_to_back():
    # Regression: the loop used to key the move on the whole transcript
    # length, so the same push landed three turns in a row.
    line = "Ship it as a hackathon demo?"
    replies = [practice_reply(line, n) for n in range(10)]
    for prev, cur in zip(replies, replies[1:]):
        assert prev != cur, f"same push twice in a row: {prev}"


def test_finding3_pushes_stay_near_25_words_per_sentence():
    lines = (
        "Strongest part is zero friction. Weakest is who needs this at 3 a.m.?",
        "The lamp hears the idea, we record it raw, nothing stands in the way.",
        "It's always there. Middle of the night, idea shows up, we record.",
    )
    for n, line in enumerate(lines):
        reply = hand_back(practice_reply(line, n), DEFAULT_CLOSER)
        for sentence in reply.replace("! ", ". ").split(". "):
            words = len(sentence.split())
            assert words <= 25, f"{words} words in one sentence: {sentence}"


def test_finding4_relisten_reoffers_the_read_as_a_yes_no_check():
    reply = relisten_reply(
        "Strongest part is zero friction. Weakest is who needs this at 3 a.m.?"
    )
    assert in_character(reply) == [], reply
    assert reply.endswith("Yes or no?")
    assert "3 a.m." in reply and "a.m.?" not in reply
    assert "Where did I lose you" not in reply


def test_finding4_relisten_handles_a_plain_question_line():
    reply = relisten_reply("Ship it as a hackathon demo?")
    assert in_character(reply) == [], reply
    assert reply.endswith("Yes or no?")
    assert "hackathon demo" in reply
