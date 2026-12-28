"""Recompute every stored weight run of one UTC day from the ledger alone and compare.

    python scripts/replay_day.py data/ledger-local-2.db 2026-12-28
"""
import json
import pathlib
import sys
from datetime import datetime, timezone

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from sunbar.ledger import Ledger          # noqa: E402
from sunbar.validator import Validator    # noqa: E402


def replay(ledger, day):
    """[(run_at, matches)] for the runs made on `day` (YYYY-MM-DD)."""
    v = Validator(chain=None, ledger=ledger, netuid=None, alphas=None)
    out = []
    for run in ledger.runs():
        if datetime.fromtimestamp(run["run_at"], timezone.utc).strftime("%Y-%m-%d") != day:
            continue
        again = v.score(run["run_at"], owners=json.loads(run["owners"]), seed=run["seed"])
        stored = json.loads(run["weights"])
        same = (again is not None and again["weights"].keys() == stored.keys()
                and all(abs(again["weights"][k] - stored[k]) < 1e-9 for k in stored))
        out.append((run["run_at"], same))
    return out


def main():
    results = replay(Ledger(sys.argv[1]), sys.argv[2])
    for run_at, same in results:
        print(run_at, "identical" if same else "DIFFERENT")
    print(f"{sum(s for _, s in results)}/{len(results)} runs reproduced")
    return 0 if results and all(s for _, s in results) else 1


if __name__ == "__main__":
    sys.exit(main())
