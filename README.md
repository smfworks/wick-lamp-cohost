# Wick: a Lamp podcast cohost

Wick is Michael's cohost for the #1 Lamp Hackathon (autonomous-ai/physical-ai, Dec 26 2026 - Jan 10 2027). The lamp already hears and speaks, so Wick is one small program: it listens to `voice/heard`, decides with `think_fast` under its own persona, and answers through `pai.say`. No audio stack, no local models: deployed programs get only the standard library and `pai`, and every module here sticks to that.

## The show

Wick runs a five-beat segment: cold open, the idea, the poke, build or kill, one takeaway. Every Wick turn is a one-line reflection, one push, two sentences max, and the mic goes back to the host every turn. A bare "no" makes Wick re-listen and re-offer its read as a yes/no check. Wick ignores its own speaker echo. The lamp's light and head carry the state: low and steady while listening, a flare on the hot take, a swing to the host's side of the desk on the hand-back.

## Layout

| Path | What it is |
|---|---|
| `main.py` | The deployable entry: `pai program deploy .` |
| `wick/loop.py` | The conversation loop: hear, think, say, log |
| `wick/persona.py` | Wick's system prompt and the two-sentence cap |
| `wick/show.py` | The state machine (idle/listening/thinking/speaking) and the light |
| `wick/transcript.py` | The rolling episode transcript fed to every reply |
| `wick/turnlog.py` | The JSONL turn log (replay data and demo evidence) |
| `tests/` | Unit checks plus end-to-end checks on the SDK's fake bridge |

## Install and check

Python 3.10 or newer, in a venv:

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest            # passes with no lamp and no simulator running
```

## Run it

Against the SDK simulator:

```sh
pai robot new lamp my-lamp
pai robot use my-lamp
pai env open dj-club --robot my-lamp   # see the lamp in 3D
python -u main.py                      # Wick starts listening
```

Play the human from a second shell (same venv, same `ROBOT`), after Wick prints that it is listening:

```sh
pai topic pub voice/heard '{"text": "I want Lamp to be my podcast cohost.", "finished": true}'
```

Put it on the lamp so it runs all day:

```sh
pai program deploy . --always
pai program logs wick
```

Every turn lands in `wick_turns.jsonl`: who, text, time, outcome. That log is what we replay to tune prompts, and it doubles as the demo evidence for the submission pack.

## Demo

- Post-tuning mock segment transcript, 5:00 and five beats: `transcripts/mock_segment.jsonl`
- Demo video: `[LINK — recorded from the live run]`

## Hackathon

- Window: Dec 26, 2026 to Jan 10, 2027, 11:59 PM PST. Wick targets the repo's "make a room for others" track: a podcast-studio room where Lamp cohosts with you.
