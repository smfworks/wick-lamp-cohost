"""Wick: deploy this folder with ``pai program deploy .`` (stdlib + pai only)."""

import pai

from wick.loop import run_wick

try:
    pai.run(run_wick)
except (pai.LampError, ValueError) as error:
    raise SystemExit(f"stopped: {error}")
