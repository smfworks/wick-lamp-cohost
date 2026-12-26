#!/usr/bin/env bash
# Step-8 mock cohost segment: boots the shadow-story simulator lamp, plays
# the full five-beat SEGMENT_SCRIPT (cold open, the idea, the poke, build
# or kill, one takeaway, with one bare "no" mid-segment), and asserts the
# show walked every beat in order with Wick in character throughout.
# Self-contained like e2e_check.sh: never depends on a lamp already
# running. The turn log is copied into the repo as the transcript the
# step-9 tuning works from.
set -euo pipefail

WICK_DIR="${WICK_DIR:-/workspace/wick}"
ENV_DIR="${ENV_DIR:-/workspace/shadow-story}"
PY="$WICK_DIR/.venv/bin/python"
PAI="$WICK_DIR/.venv/bin/pai"
MOCK_LOG="$ENV_DIR/wick_turns_mock.jsonl"

cd "$ENV_DIR"

# 1. Start the sim lamp (pai env open refuses to run inside a working folder).
( cd "$(dirname "$ENV_DIR")" && $PAI env open shadow-story --robot lamp --no-open --json ) > /dev/null

# 2. Wait, bounded, for the bridge address from .pai-env.json.
robot=$("$PY" -c "import json; print(json.load(open('.pai-env.json'))['robot'])")
host="${robot%%:*}"; port="${robot##*:}"
up=0
for _ in $(seq 1 60); do
    if (exec 3<>"/dev/tcp/$host/$port") 2>/dev/null; then up=1; break; fi
    sleep 1
done
[ "$up" = 1 ] || { echo "FAIL: lamp bridge $robot never came up"; exit 1; }
echo "lamp up on $robot"

# 3. Sync the current loop into the env folder (copies, not links).
mkdir -p "$ENV_DIR/wick"
cp -f "$WICK_DIR/main.py" "$ENV_DIR/"
cp -f "$WICK_DIR/wick/"*.py "$ENV_DIR/wick/"

# 4. Run the loop bounded: exits after all scripted lines are taken or the
#    listen window closes. Clear the log first: the loop appends.
rm -f "$MOCK_LOG"
timeout 300 "$PY" -c "
import pai
from wick.loop import run_wick

def main():
    run_wick(log_path='wick_turns_mock.jsonl', listen_seconds=250, max_lines=10)

pai.run(main)
" > /tmp/wick_mock_driver.out 2>&1 &
driver=$!

# 5. Play the full segment: let the loop subscribe, then publish each host
#    line in beat order. Bounded and loud when the first reply never lands.
"$PY" - "$MOCK_LOG" "$PAI" <<'EOF'
import json, subprocess, sys, time

log_path, pai = sys.argv[1], sys.argv[2]
from wick.script import SEGMENT_SCRIPT

def pub(text):
    subprocess.run(
        [pai, "topic", "pub", "voice/heard",
         json.dumps({"text": text, "finished": True}),
         "--robot", "lamp", "--json"],
        check=True, capture_output=True,
    )

def first_wick_reply(deadline):
    while time.time() < deadline:
        try:
            with open(log_path) as f:
                for line in f:
                    try:
                        row = json.loads(line)
                    except ValueError:
                        continue  # row still being written
                    if row.get("who") == "wick":
                        return row.get("text") or ""
        except FileNotFoundError:
            pass
        time.sleep(1)
    return None

time.sleep(4)  # the loop subscribes on entry; publishing earlier is lost
pub(SEGMENT_SCRIPT[0])
if not first_wick_reply(time.time() + 120):
    print("FAIL: Wick never replied to the opening line", file=sys.stderr)
    sys.exit(1)
for line in SEGMENT_SCRIPT[1:]:
    pub(line)
    time.sleep(2)
print(f"played the full segment: {len(SEGMENT_SCRIPT)} host lines")
EOF

rc=0; wait "$driver" || rc=$?
if [ "$rc" != 0 ]; then
    echo "FAIL: loop driver exited $rc; last output:"
    tail -15 /tmp/wick_mock_driver.out
    exit 1
fi

# 6. Assert the transcript: every line heard, one re-listen, one Wick turn
#    per host line (the re-listen speaks its yes/no re-offer), all five
#    beats walked in order, Wick never takes two turns in a row, every
#    reply spoken and in character.
"$PY" - "$MOCK_LOG" <<'EOF'
import json, sys

from wick.persona import in_character
from wick.script import SEGMENT_SCRIPT
from wick.show import SEGMENTS

def norm(text):
    return " ".join((text or "").lower().split()).strip(" .!?,\"'")

with open(sys.argv[1]) as f:
    rows = [json.loads(line) for line in f if line.strip()]
michael = [r for r in rows if r.get("who") == "michael"]
wick = [r for r in rows if r.get("who") == "wick"]

scripted = {norm(line) for line in SEGMENT_SCRIPT}
heard = {norm(r.get("text")) for r in michael}
assert scripted <= heard, f"segment lines missing from the log: {scripted - heard}"
assert len(michael) == len(SEGMENT_SCRIPT), \
    f"expected {len(SEGMENT_SCRIPT)} heard rows, got {len(michael)}: {rows}"

relistens = [r for r in michael if r.get("outcome") == "relisten"]
assert len(relistens) == 1 and norm(relistens[0].get("text")) == "no", \
    f"expected exactly one re-listen for the bare 'no': {relistens}"

expected_replies = len(SEGMENT_SCRIPT)  # the re-listen speaks its re-offer
assert len(wick) == expected_replies, \
    f"expected {expected_replies} replies, got {len(wick)}: {rows}"

outcomes = [r.get("outcome") for r in wick]
assert all(o == "spoken" for o in outcomes), f"replies not all spoken: {outcomes}"

# The five-beat walk: the segment field on each reply row, in order, must
# follow the show machine's rule (every second host line, next beat) and
# reach the last beat.
beats = [r.get("segment") for r in wick]
expected_beats = [SEGMENTS[min(i // 2, len(SEGMENTS) - 1)] for i in range(1, len(wick) + 1)]
assert beats == expected_beats, f"beat walk off: {beats} != {expected_beats}"

# Wick never takes two turns in a row (persona card, turn protocol).
for prev, cur in zip(rows, rows[1:]):
    assert not (prev.get("who") == "wick" and cur.get("who") == "wick"), \
        f"Wick took two turns in a row: {prev.get('text')} then {cur.get('text')}"

for r in wick:
    problems = in_character(r.get("text") or "")
    assert not problems, f"reply out of character: {problems}: {r.get('text')}"

standins = [r.get("text") for r in wick if "stand-in" in (r.get("text") or "").lower()]
assert not standins, f"the SDK stand-in got spoken: {standins}"
brains = {r.get("brain") for r in wick}
assert brains == {"practice"}, f"replies not labeled practice: {brains}"

print(f"MOCK SEGMENT OK: heard {len(michael)} (1 relisten), replies {len(wick)}, "
      f"beats walked: {' -> '.join(dict.fromkeys(beats))}")
EOF

# 7. Keep the transcript in the repo: this is what step-9 tuning reads.
mkdir -p "$WICK_DIR/transcripts"
cp -f "$MOCK_LOG" "$WICK_DIR/transcripts/mock_segment.jsonl"

# 8. Tear the sim lamp down by its port so nothing is left running.
pid=$(ss -tlnp 2>/dev/null | grep ":$port " | grep -oP 'pid=\K[0-9]+' | head -1 || true)
if [ -n "${pid:-}" ]; then kill "$pid" 2>/dev/null || true; fi
echo "lamp on $port stopped"
