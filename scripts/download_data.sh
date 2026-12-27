#!/usr/bin/env bash
# Downloads about 1.2 GB into data/. Respect the providers' rate limits.
set -euo pipefail
cd "$(dirname "$0")/.."; mkdir -p data; cd data

NESO=https://api.neso.energy/dataset/91c0c70e-0ef5-4116-b6fa-7ad084b5e0e8/resource
curl -fsSL -o neso_embedded_archive_2024.csv "$NESO/06abd00a-ef6b-488b-9b6d-5e08fdc0c890/download/embedded_archive_2024.csv"; sleep 2
curl -fsSL -o neso_embedded_archive_2025.csv "$NESO/fc13df13-2dad-4a1c-b9e3-4569efba4955/download/embedded_archive_2025.csv"; sleep 2

for y in 2024 2025 2026; do
  end="$y-12-31T23:30:00"; [ "$y" = 2026 ] && end=2026-12-27T12:00:00
  curl -fsS -o "pvlive_$y.json" "https://api.pvlive.uk/pvlive/api/v4/gsp/0?start=$y-01-01T00:30:00&end=$end&extra_fields=capacity_mwp,updated_gmt"; sleep 2
done

i=0
for p in 50.8,-3.8 51.3,-0.5 51.5,-2.5 52.4,0.5 52.5,-1.8 53.6,-1.0 54.8,-1.6 56.0,-3.8; do
  i=$((i+1))
  curl -fsS -o "weather_$i.json" "https://previous-runs-api.open-meteo.com/v1/forecast?latitude=${p%,*}&longitude=${p#*,}&hourly=shortwave_radiation_previous_day1,cloud_cover_previous_day1,temperature_2m_previous_day1&start_date=2024-01-01&end_date=2026-12-27&timezone=GMT"; sleep 3
done
