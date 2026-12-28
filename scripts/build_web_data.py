"""web/data/results.json from the files in results/, so the site never carries hand-typed numbers."""
import json
import pathlib
import shutil

ROOT = pathlib.Path(__file__).resolve().parent.parent
RES = ROOT / "results"
PASS_MARK = 3.0

ATTACKS = (
    ("echo_bar", "Echo the bar", "Send back the corrected public forecast."),
    ("exact_copy", "Exact copy", "Post another miner's numbers as your own."),
    ("noisy_copies", "20 noisy copies", "Flood the subnet with slightly shaken clones."),
    ("widened", "Stretch the range", "Copy the median, widen the range by 200 MW each side."),
    ("shifted", "Shift by 100 MW", "Copy and add a constant."),
    ("blended", "Blend with the public forecast", "Copy, then mix 30% of the public forecast in."),
    ("midday_shift", "Shift at midday only", "Copy and add 150 MW from 10:00 to 14:00 UTC."),
)


def build():
    replay = json.loads((RES / "replay_v3_results.json").read_text())["leads_2025"]
    sim = json.loads((RES / "simulate_results.json").read_text())["runs"]["2025"]["median_only_new_floor"]
    one = replay["1"]
    skills = [v["skill"] for v in replay.values()]
    return {
        "mae_1h": {"neso": one["mae_neso"], "bar": one["mae_bar"], "model": one["mae_model"]},
        "skill": {"min": min(skills), "max": max(skills), "pass_mark": PASS_MARK},
        "attacks": [{"name": n, "detail": d, "share_pct": sim[k]} for k, n, d in ATTACKS],
        "honest": {"weather_model": sim["weather_model"], "no_weather_model": sim["no_weather_model"],
                   "withheld": sim["withheld"]},
    }


if __name__ == "__main__":
    shutil.copy(ROOT / "whitepaper" / "Sunbar-whitepaper.pdf", ROOT / "web")  # served by the site itself
    out = ROOT / "web" / "data" / "results.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(build(), indent=1) + "\n")
    print(out.read_text())
