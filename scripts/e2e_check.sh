#!/usr/bin/env bash
# End-to-end check for Wick's conversation loop (step 6): boots the
# shadow-story simulator lamp itself, runs the loop against it, and plays
# the persona card's scripted host lines. Mid-run it reads Wick's first
# reply from the live turn log and injects it back as a heard line (the
# self-echo the mic would deliver), and one line is a bare "no" (the
# re-listen trigger). Exit 0 only when every scripted line was heard, the
# echo was ignored, the bare "no" got a re-listen that re-offers the read
# as a yes/no check, and
# every reply was spoken and in character. Self-contained: never depends
# on a lamp that is already running (that is how the old check rotted).
set -euo pipefail

WICK_DIR="${WICK_DIR:-/workspace/wick}"
ENV_DIR="${ENV_DIR:-/workspace/shadow-story}"
PY="$WICK_DIR/.venv/bin/python"
PAI="$WICK_DIR/.venv/bin/pai"
E2E_LOG="$ENV_DIR/wick_turns_e2e.jsonl"

cd "$ENV_DIR"

# 1. Start the sim lamp (reopening keeps edits; --no-open prints the viewer only).
#    pai env open refuses to run inside a working folder, so run it from the parent.
( cd "$(dirname "$ENV_DIR")" && $PAI env open shadow-story --robot lamp --no-open --json )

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

# 4. Run the loop bounded: exits after 5 taken lines or a 250 s listen window.
#    Clear the log first: the loop appends, so a log left by an earlier run
#    would leak old rows into the assertion below.
rm -f "$E2E_LOG"
timeout 300 "$PY" -c "
import pai
from wick.loop import run_wick

def main():
    run_wick(log_path='wick_turns_e2e.jsonl', listen_seconds=250, max_lines=5)

pai.run(main)
" > /tmp/wick_e2e_driver.out 2>&1 &
driver=$!

# 5. Play the scripted segment: let the loop subscribe, publish the first
#    host line, wait for Wick's reply in the live log, inject that reply
#    back as the echo, then publish the rest (including the bare "no").
#    Bounded: gives up loudly if the first reply never lands.
"$PY" - "$E2E_LOG" "$PAI" <<'EOF'
import json, subprocess, sys, time

log_path, pai = sys.argv[1], sys.argv[2]
from wick.script import SCRIPTED_HOST_LINES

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
pub(SCRIPTED_HOST_LINES[0])
reply = first_wick_reply(time.time() + 120)
if not reply:
    print("FAIL: Wick never replied to the first scripted line", file=sys.stderr)
    sys.exit(1)
pub(reply)  # the self-echo: Wick must ignore its own line coming back
time.sleep(2)
for line in SCRIPTED_HOST_LINES[1:]:
    pub(line)
    time.sleep(2)
print(f"injected {len(SCRIPTED_HOST_LINES)} scripted lines plus one echo")
EOF

rc=0; wait "$driver" || rc=$?
if [ "$rc" != 0 ]; then
    echo "FAIL: loop driver exited $rc; last output:"
    tail -15 /tmp/wick_e2e_driver.out
    exit 1
fi

# 6. Assert the turn log: 5 heard rows (echo absent), 5 replies all spoken
#    and in character, the bare "no" logged as a re-listen and answered
#    with the yes/no re-offer.
"$PY" - "$E2E_LOG" <<'EOF'
import json, sys

from wick.persona import in_character
from wick.script import SCRIPTED_HOST_LINES

def norm(text):
    return " ".join((text or "").lower().split()).strip(" .!?,\"'")

with open(sys.argv[1]) as f:
    rows = [json.loads(line) for line in f if line.strip()]
michael = [r for r in rows if r.get("who") == "michael"]
wick = [r for r in rows if r.get("who") == "wick"]

heard = {norm(r.get("text")) for r in michael}
scripted = {norm(line) for line in SCRIPTED_HOST_LINES}
assert len(michael) == 5, f"expected 5 heard rows, got {len(michael)}: {rows}"
assert scripted <= heard, f"scripted lines missing from the log: {scripted - heard}"
assert len(wick) == 5, f"expected 5 reply rows, got {len(wick)}: {rows}"

outcomes = [r.get("outcome") for r in wick]
assert all(o == "spoken" for o in outcomes), f"reply outcomes not all spoken: {outcomes}"

relisten = [r for r in michael if r.get("outcome") == "relisten"]
assert len(relisten) == 1 and norm(relisten[0].get("text")) == "no", \
    f"expected exactly one re-listen row for the bare 'no': {relisten}"

echoed = [r.get("text") for r in wick if norm(r.get("text")) in heard]
assert not echoed, f"Wick answered its own line back: {echoed}"

for r in wick:
    problems = in_character(r.get("text") or "")
    assert not problems, f"reply out of character: {problems}: {r.get('text')}"

standins = [r.get("text") for r in wick if "stand-in" in (r.get("text") or "").lower()]
assert not standins, f"the SDK stand-in got spoken: {standins}"
brains = [r.get("brain") for r in wick]
assert brains and all(b == "practice" for b in brains), f"replies not labeled practice: {brains}"

print(f"E2E OK: heard {len(michael)} (1 relisten), replies {len(wick)}, "
      f"echo ignored, outcomes {outcomes}")
EOF

# 7. Tear the sim lamp down by its port so nothing is left running.
pid=$(ss -tlnp 2>/dev/null | grep ":$port " | grep -oP 'pid=\K[0-9]+' | head -1 || true)
if [ -n "${pid:-}" ]; then kill "$pid" 2>/dev/null || true; fi
echo "lamp on $port stopped"
