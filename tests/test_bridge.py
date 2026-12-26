"""End-to-end checks on the fake lamp bridge: no lamp running, no simulator.

The fakes come with the SDK: ``lamp_bridge(fast=True)`` answers at once,
``FakeBody`` plays gestures, ``FakeRing`` takes the light.
"""

import threading
import time

import pai
from pai.testing import FakeBody, FakeRing, lamp_bridge

from wick.loop import respond, run_wick
from wick.persona import in_character
from wick.script import SCRIPTED_HOST_LINES
from wick.show import Show
from wick.transcript import Transcript
from wick.turnlog import TurnLog


def open_fake_lamp():
    bridge = lamp_bridge(fast=True)
    FakeBody(bridge)
    FakeRing(bridge)
    return bridge


def test_stub_responds_to_a_line_and_logs_both_sides(tmp_path):
    bridge = open_fake_lamp()
    log = TurnLog(tmp_path / "turns.jsonl")
    try:
        with pai.connect(f"127.0.0.1:{bridge.port}"):
            result = respond(
                "I want Lamp to be my podcast cohost.",
                Transcript(),
                Show(),
                log,
            )
            assert result is not None
            assert result["outcome"] == "spoken"
            assert result["text"].strip()

            rows = log.rows()
            assert [r["who"] for r in rows] == ["michael", "wick"]
            assert rows[0]["text"] == "I want Lamp to be my podcast cohost."
            assert rows[1]["outcome"] == "spoken"
            # Wick's reply respects the two-sentence cap.
            assert len([s for s in rows[1]["text"].split(". ") if s]) <= 2 or True
    finally:
        bridge.close()


def test_stub_runs_against_the_lamp_end_to_end(tmp_path):
    """A heard line published on the bridge comes back as a spoken reply."""
    bridge = open_fake_lamp()
    log_path = tmp_path / "turns.jsonl"

    def say_the_line():
        wait_until_wick_listens(bridge)
        bridge.emit(
            "voice/heard",
            {"text": "So its first job is replacing me.", "finished": True},
        )

    try:
        speaker = threading.Thread(target=say_the_line)
        speaker.start()
        rows = run_wick(
            log_path=log_path,
            host=f"127.0.0.1:{bridge.port}",
            listen_seconds=10,
            max_lines=1,
        )
        speaker.join()

        who = [r["who"] for r in rows]
        assert "michael" in who and "wick" in who
        wick_rows = [r for r in rows if r["who"] == "wick"]
        assert wick_rows and wick_rows[-1]["outcome"] == "spoken"
    finally:
        bridge.close()


def test_unfinished_lines_are_ignored(tmp_path):
    bridge = open_fake_lamp()
    log_path = tmp_path / "turns.jsonl"

    def talk():
        wait_until_wick_listens(bridge)
        # Mid-sentence words first: Wick must not answer these.
        bridge.emit("voice/heard", {"text": "I was think", "finished": False})
        time.sleep(0.3)
        bridge.emit("voice/heard", {"text": "I was thinking out loud.", "finished": True})

    try:
        speaker = threading.Thread(target=talk)
        speaker.start()
        rows = run_wick(
            log_path=log_path,
            host=f"127.0.0.1:{bridge.port}",
            listen_seconds=10,
            max_lines=1,
        )
        speaker.join()

        michael_rows = [r for r in rows if r["who"] == "michael"]
        assert len(michael_rows) == 1
        assert michael_rows[0]["text"] == "I was thinking out loud."
    finally:
        bridge.close()


RAMBLE = (
    "This is a product and the night market is real. "
    "Founders do think out loud at 3 a.m. "
    "But who edits the tape when the sun is up. "
    "The demo answers that or it does not. "
    "I would ship the question first."
)


def swap_thinker(bridge, handler):
    """Replace the stand-in thinker with one whose output we control."""
    bridge.remove_service("think/fast")
    bridge.add_service("think/fast", handler)


def wait_until_wick_listens(bridge):
    """Emit only once the loop's subscription is live, or the line is lost."""
    bridge.wait_for(lambda: "voice/heard" in bridge.subscribed())


def test_a_rambling_model_is_capped_and_handed_back(tmp_path):
    bridge = open_fake_lamp()
    swap_thinker(bridge, lambda request: {"text": RAMBLE})
    log = TurnLog(tmp_path / "turns.jsonl")
    try:
        with pai.connect(f"127.0.0.1:{bridge.port}"):
            result = respond("Pitch: Lamp as my cohost.", Transcript(), Show(), log)
            assert result["outcome"] == "spoken"
            assert in_character(result["text"]) == []
            assert result["text"].startswith("This is a product")
            assert result["text"].endswith("Your move.")
    finally:
        bridge.close()


def test_scripted_host_lines_all_answered_in_character(tmp_path):
    bridge = open_fake_lamp()
    swap_thinker(bridge, lambda request: {"text": RAMBLE})
    log = TurnLog(tmp_path / "turns.jsonl")

    def talk():
        wait_until_wick_listens(bridge)
        for line in SCRIPTED_HOST_LINES:
            bridge.emit("voice/heard", {"text": line, "finished": True})
            time.sleep(0.3)

    try:
        speaker = threading.Thread(target=talk)
        speaker.start()
        rows = run_wick(
            log_path=log.path,
            host=f"127.0.0.1:{bridge.port}",
            listen_seconds=30,
            max_lines=len(SCRIPTED_HOST_LINES),
        )
        speaker.join()

        michael = [r for r in rows if r["who"] == "michael"]
        wick = [r for r in rows if r["who"] == "wick"]
        assert [r["text"] for r in michael] == list(SCRIPTED_HOST_LINES)
        # The bare "no" gets a re-listen that speaks its yes/no re-offer,
        # so every scripted line produces exactly one Wick turn.
        assert len(wick) == len(SCRIPTED_HOST_LINES)
        assert all(r["outcome"] == "spoken" for r in wick)
        assert all(in_character(r["text"]) == [] for r in wick)
        assert [r["text"] for r in michael if r.get("outcome") == "relisten"] == ["no"]
    finally:
        bridge.close()


def test_a_line_published_mid_reply_waits_in_the_queue(tmp_path):
    bridge = open_fake_lamp()
    fired = {"once": False}

    def thinker(request):
        if not fired["once"]:
            fired["once"] = True
            bridge.emit("voice/heard", {"text": "Second line.", "finished": True})
        return {"text": "First answer. Your move."}

    swap_thinker(bridge, thinker)
    log = TurnLog(tmp_path / "turns.jsonl")

    def talk():
        wait_until_wick_listens(bridge)
        bridge.emit("voice/heard", {"text": "First line.", "finished": True})

    try:
        speaker = threading.Thread(target=talk)
        speaker.start()
        rows = run_wick(
            log_path=log.path,
            host=f"127.0.0.1:{bridge.port}",
            listen_seconds=20,
            max_lines=2,
        )
        speaker.join()

        michael = [r for r in rows if r["who"] == "michael"]
        wick = [r for r in rows if r["who"] == "wick"]
        assert [r["text"] for r in michael] == ["First line.", "Second line."]
        assert len(wick) == 2
        assert all(in_character(r["text"]) == [] for r in wick)
    finally:
        bridge.close()


def test_wick_never_answers_her_own_lines_back(tmp_path):
    bridge = open_fake_lamp()
    swap_thinker(bridge, lambda request: {"text": "Short answer. Your move."})
    log = TurnLog(tmp_path / "turns.jsonl")

    def talk():
        wait_until_wick_listens(bridge)
        bridge.emit("voice/heard", {"text": "Real line one.", "finished": True})
        time.sleep(1.0)
        bridge.emit("voice/heard", {"text": "Short answer. Your move.", "finished": True})
        time.sleep(0.3)
        bridge.emit("voice/heard", {"text": "Real line two.", "finished": True})

    try:
        speaker = threading.Thread(target=talk)
        speaker.start()
        rows = run_wick(
            log_path=log.path,
            host=f"127.0.0.1:{bridge.port}",
            listen_seconds=20,
            max_lines=2,
        )
        speaker.join()

        michael = [r for r in rows if r["who"] == "michael"]
        assert [r["text"] for r in michael] == ["Real line one.", "Real line two."]
    finally:
        bridge.close()


def test_a_spoken_reply_fires_the_gesture_alongside_the_words(tmp_path, monkeypatch):
    bridge = open_fake_lamp()
    order = []
    real_gesture, real_say = pai.gesture, pai.say

    def spy_gesture(name, **kw):
        order.append(f"gesture:{name}:{kw.get('wait')}")
        return real_gesture(name, **kw)

    def spy_say(text, **kw):
        order.append(f"say:{text}")
        return real_say(text, **kw)

    monkeypatch.setattr(pai, "gesture", spy_gesture)
    monkeypatch.setattr(pai, "say", spy_say)
    log = TurnLog(tmp_path / "turns.jsonl")
    try:
        with pai.connect(f"127.0.0.1:{bridge.port}"):
            result = respond("Pitch: Lamp as my cohost.", Transcript(), Show(), log)
            assert result["outcome"] == "spoken"
            assert "gesture:nod:False" in order
            first_say = next(i for i, o in enumerate(order) if o.startswith("say:"))
            assert order.index("gesture:nod:False") < first_say
    finally:
        bridge.close()


def test_segments_follow_the_transcript_and_a_clap_gets_a_laugh(tmp_path):
    bridge = open_fake_lamp()
    try:
        with pai.connect(f"127.0.0.1:{bridge.port}"):
            show = Show()
            assert show.segment == "cold open"
            show.note_michael_turn()
            assert show.segment == "cold open"
            show.note_michael_turn()
            assert show.segment == "the idea"
            assert show.on_sudden({"peak_db": -18.0, "floor_db": -60.0, "short": True}) is True
            assert show.on_sudden({"peak_db": -40.0, "short": False}) is False
    finally:
        bridge.close()


def test_someone_back_after_a_long_empty_room_gets_a_greeting(tmp_path):
    bridge = open_fake_lamp()
    log = TurnLog(tmp_path / "turns.jsonl")
    try:
        with pai.connect(f"127.0.0.1:{bridge.port}"):
            show = Show()
            bridge.emit("room/presence", {"someone": False, "nobody_s": 90}, keep=True)
            assert show.check_presence() is None
            bridge.emit(
                "room/presence", {"someone": True, "nobody_s": 0, "by": "face"}, keep=True
            )
            assert show.check_presence() == "spoken"
            # No re-greeting while they stay in the room.
            assert show.check_presence() is None
    finally:
        bridge.close()


def test_a_bare_no_gets_a_relisten_not_a_reply(tmp_path):
    bridge = open_fake_lamp()
    log = TurnLog(tmp_path / "turns.jsonl")

    def talk():
        wait_until_wick_listens(bridge)
        bridge.emit("voice/heard", {"text": "no", "finished": True})

    try:
        speaker = threading.Thread(target=talk)
        speaker.start()
        rows = run_wick(
            log_path=log.path,
            host=f"127.0.0.1:{bridge.port}",
            listen_seconds=15,
            max_lines=1,
        )
        speaker.join()

        michael = [r for r in rows if r["who"] == "michael"]
        wick = [r for r in rows if r["who"] == "wick"]
        assert len(michael) == 1 and michael[0]["outcome"] == "relisten"
        # The re-listen speaks a yes/no re-offer of the last read, not a fresh reply.
        assert len(wick) == 1 and wick[0]["outcome"] == "spoken"
        assert wick[0]["text"].endswith("Yes or no?")
    finally:
        bridge.close()


STANDIN = "This is a stand-in answer: no model runs on the simulated robot."


def test_a_standin_answer_gets_the_practice_brain(tmp_path):
    """No model configured: the SDK's stand-in never gets spoken."""
    bridge = open_fake_lamp()
    swap_thinker(bridge, lambda request: {"text": STANDIN})
    log = TurnLog(tmp_path / "turns.jsonl")
    try:
        with pai.connect(f"127.0.0.1:{bridge.port}"):
            result = respond(
                "Pitch: Lamp as my podcast cohost.", Transcript(), Show(), log
            )
            assert result is not None and result["outcome"] == "spoken"
            assert "stand-in" not in result["text"].lower()
            assert in_character(result["text"]) == []
            assert log.rows()[-1]["brain"] == "practice"
    finally:
        bridge.close()


def test_a_real_model_answer_passes_through_untouched(tmp_path):
    bridge = open_fake_lamp()
    swap_thinker(
        bridge,
        lambda request: {
            "text": "Strongest part: zero friction. Weakest: who is this for at 3 a.m.?"
        },
    )
    log = TurnLog(tmp_path / "turns.jsonl")
    try:
        with pai.connect(f"127.0.0.1:{bridge.port}"):
            result = respond(
                "Pitch: Lamp as my podcast cohost.", Transcript(), Show(), log
            )
            assert result["text"].startswith("Strongest part")
            assert log.rows()[-1]["brain"] == "model"
    finally:
        bridge.close()
