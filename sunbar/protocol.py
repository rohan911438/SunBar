"""The 63-byte submission that a miner seals. See docs/PROTOCOL.md.

This module handles the plaintext only. Timelock encryption and the chain
commitment are not implemented yet.
"""
import struct

VERSION = 1
LEADS = (1, 2, 4, 6)   # hours ahead
SKIP = 65535           # reserved value: "no forecast for this lead"
_FMT = ">BH32sI12H"
SIZE = struct.calcsize(_FMT)


class Rejected(ValueError):
    """The whole message is discarded; the miner is scored as the bar."""


def round_id(boundary_unix):
    """Identifier of the round for a half-hour boundary (Unix seconds)."""
    if boundary_unix % 1800:
        raise ValueError("boundary must fall on a half hour")
    return boundary_unix // 1800


def encode(netuid, hotkey, rid, forecasts):
    """forecasts: {lead: (q10, q50, q90) in MW}; a missing lead is skipped."""
    if len(hotkey) != 32:
        raise ValueError("hotkey must be the 32-byte public key")
    values = []
    for lead in LEADS:
        q = forecasts.get(lead)
        if q is None:
            values += [SKIP] * 3
            continue
        ints = [round(v) for v in q]
        if len(ints) != 3 or not all(0 <= v < SKIP for v in ints):
            raise ValueError(f"bad quantiles for lead {lead}: {q}")
        values += ints
    return struct.pack(_FMT, VERSION, netuid, hotkey, rid, *values)


def decode(payload, netuid, hotkey, rid, capacity_mw):
    """Return {lead: (q10, q50, q90) or None}. The caller states who sent it and when."""
    if len(payload) != SIZE:
        raise Rejected("wrong length")
    version, p_netuid, p_hotkey, p_rid, *values = struct.unpack(_FMT, payload)
    if version != VERSION:
        raise Rejected("wrong version")
    if p_netuid != netuid:
        raise Rejected("wrong subnet")
    if p_hotkey != hotkey:
        raise Rejected("sealed by a different key")   # stops copied ciphertexts
    if p_rid != rid:
        raise Rejected("wrong round")
    out = {}
    for i, lead in enumerate(LEADS):
        q = values[3 * i:3 * i + 3]
        if q == [SKIP] * 3:
            out[lead] = None
            continue
        if any(v > capacity_mw for v in q):   # also catches a partial SKIP
            raise Rejected("value above installed capacity")
        out[lead] = tuple(sorted(q))          # sorting never increases pinball loss
    return out
