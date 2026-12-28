"""Train the reference miner on everything in data/ and write models/. Run scripts/download_data.sh first."""
import json
import pathlib
import sys

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from sunbar import bar as B, data, model  # noqa: E402

D = ROOT / "data"


def main():
    f = data.join_neso(data.read_neso_recent(p) for p in sorted(D.glob("neso_embedded_archive_20*.csv")))
    a = data.read_pvlive(sorted(D.glob("pvlive_20*.json")))
    w = model.weather_frame(json.loads(p.read_text())["hourly"] for p in sorted(D.glob("weather_*.json")))
    alphas = {int(k): v for k, v in json.loads((ROOT / "sunbar" / "bar_params.json").read_text())["alphas"].items()}
    ends = pd.date_range(pd.Timestamp("2024-01-02", tz="UTC"), a.index.max(), freq="30min")
    d = B.add_bar(B.build_items(f, a, ends), alphas)
    booster, spread = model.train(d, w)
    (ROOT / "models").mkdir(exist_ok=True)
    booster.save_model(str(ROOT / "models" / "median.txt"))
    (ROOT / "models" / "range.json").write_text(json.dumps(spread) + "\n")
    print(f"trained on {len(d)} items up to {d.end.max()}")


if __name__ == "__main__":
    main()
