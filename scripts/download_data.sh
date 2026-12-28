#!/usr/bin/env bash
# Downloads about 1.7 GB into data/. Respect the providers' rate limits.
# Run again at any time to bring the 2026 files up to date.
set -euo pipefail
cd "$(dirname "$0")/.."; mkdir -p data; cd data

get() { curl -fsSL --retry 3 --retry-delay 10 -o "$1.part" "$2" && mv "$1.part" "$1"; sleep "${3:-2}"; }
once() { [ -s "$1" ] || get "$@"; }

NESO=https://api.neso.energy/dataset/91c0c70e-0ef5-4116-b6fa-7ad084b5e0e8/resource
once neso_embedded_archive_2024.csv "$NESO/06abd00a-ef6b-488b-9b6d-5e08fdc0c890/download/embedded_archive_2024.csv"
once neso_embedded_archive_2025.csv "$NESO/fc13df13-2dad-4a1c-b9e3-4569efba4955/download/embedded_archive_2025.csv"
get neso_embedded_archive_2026.csv "https://api.neso.energy/datastore/dump/31861619-0b86-47ba-bac2-d008a760af54"

now=$(date -u +%Y-%m-%dT%H:%M:%S)
for y in 2024 2025; do
  once "pvlive_$y.json" "https://api.pvlive.uk/pvlive/api/v4/gsp/0?start=$y-01-01T00:30:00&end=$y-12-31T23:30:00&extra_fields=capacity_mwp,updated_gmt"
done
get pvlive_2026.json "https://api.pvlive.uk/pvlive/api/v4/gsp/0?start=2026-01-01T00:30:00&end=$now&extra_fields=capacity_mwp,updated_gmt"

# Weather is only needed to train or replay; the running miner fetches its own.
i=0
for p in 50.8,-3.8 51.3,-0.5 51.5,-2.5 52.4,0.5 52.5,-1.8 53.6,-1.0 54.8,-1.6 56.0,-3.8; do
  i=$((i+1))
  once "weather_$i.json" "https://previous-runs-api.open-meteo.com/v1/forecast?latitude=${p%,*}&longitude=${p#*,}&hourly=shortwave_radiation_previous_day1,cloud_cover_previous_day1,temperature_2m_previous_day1&start_date=2024-01-01&end_date=$(date -u +%Y-%m-%d)&timezone=GMT" 3
  once "weather_each_$i.json" "https://previous-runs-api.open-meteo.com/v1/forecast?latitude=${p%,*}&longitude=${p#*,}&hourly=shortwave_radiation_previous_day1&models=ecmwf_ifs025,icon_seamless,gfs_seamless,ukmo_seamless,meteofrance_seamless&start_date=2024-01-01&end_date=$(date -u +%Y-%m-%d)&timezone=GMT" 3
done
echo "data ready"
