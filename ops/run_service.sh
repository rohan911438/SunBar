#!/usr/bin/env bash
# Keep one Sunbar process running; restart it if it stops.   ops/run_service.sh <name> <command...>
set -u
cd "$(dirname "$0")/.."; mkdir -p data
name=$1; shift
exec 9>"data/$name.lock"
flock -n 9 || { echo "$name is already running"; exit 0; }
while true; do
  echo "$(date -u +%FT%TZ) starting $name" >> "data/$name.log"
  "$@" >> "data/$name.log" 2>&1
  echo "$(date -u +%FT%TZ) $name stopped with code $?, restarting in 30 s" >> "data/$name.log"
  sleep 30
done
