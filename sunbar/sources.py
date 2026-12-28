"""Fetch PV_Live and the newest NESO forecast file. Standard library only."""
import json
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

PVLIVE = "https://api.pvlive.uk/pvlive/api/v4/gsp/0"
NESO_PACKAGE = ("https://api.neso.energy/api/3/action/datapackage_show"
                "?id=91c0c70e-0ef5-4116-b6fa-7ad084b5e0e8")
NESO_RESOURCE = "embedded_solar_and_wind_forecast"
AGENT = {"User-Agent": "sunbar/0.1 (+https://github.com/rohan911438/Bittensor)"}


def get(url, tries=4, wait=5.0, timeout=30, opener=urllib.request.urlopen, sleep=time.sleep):
    """GET with exponential back-off. Raises after the last try."""
    for attempt in range(tries):
        try:
            with opener(urllib.request.Request(url, headers=AGENT), timeout=timeout) as r:
                return r.read()
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError):
            if attempt == tries - 1:
                raise
            sleep(wait * 2 ** attempt)


def pvlive_url(now=None, hours=48):
    now = now or datetime.now(timezone.utc)
    fmt = "%Y-%m-%dT%H:%M:%S"
    start = (now - timedelta(hours=hours)).strftime(fmt)
    return f"{PVLIVE}?start={start}&end={now.strftime(fmt)}&extra_fields=capacity_mwp,updated_gmt"


def neso_url(package_bytes):
    """Address of the current forecast file; its name changes with every issue."""
    for r in json.loads(package_bytes)["result"]["resources"]:
        if r.get("name") == NESO_RESOURCE:
            return r["path"]
    raise ValueError("NESO forecast resource not found")
