#!/usr/bin/env python3
"""Read-only inspection of 28243021 replay. Requires faf-replay-parser==0.6.0."""
import argparse
import collections
import struct

import fafreplay
from fafreplay import commands


def inspect(path):
    with open(path, "rb") as f:
        data = fafreplay.extract_scfa(f)
    parsed = fafreplay.Parser(commands=list(range(commands.MAX)), save_commands=True).parse(data)
    tick = 0
    warped = set()
    for event in parsed["body"]["commands"]:
        if event["name"] == "Advance":
            tick += event["ticks"]
        elif event["name"] == "WarpEntity" and tick == 25362:
            warped.add(event["unit"])
        elif event["name"] == "IssueCommand" and tick in (25414, 27562):
            ids = set(event["entity_ids"])
            print(f"t={tick / 10:.1f} IssueCommand type={event['type']} units={len(ids)} overlap_warp={len(ids & warped)} target={event['target']}")
    # Binding 0.6.0 omits the last 4 floats of WarpEntity. Parse packet
    # boundaries and the full payload to inspect the common destination.
    offset = fafreplay.body_offset(data)
    tick = 0
    positions = collections.Counter()
    while offset < len(data):
        if offset + 3 > len(data):
            raise ValueError("truncated replay packet header")
        kind, size = struct.unpack_from("<BH", data, offset)
        if size < 3 or offset + size > len(data):
            raise ValueError("invalid replay packet size")
        payload = data[offset + 3:offset + size]
        offset += size
        if kind == commands.Advance:
            tick += struct.unpack("<I", payload)[0]
        elif kind == commands.WarpEntity and tick == 25362:
            if len(payload) != 32:
                raise ValueError("unexpected WarpEntity payload size")
            positions[struct.unpack_from("<3f", payload, 20)] += 1
    print(f"t=2536.2 WarpEntity units={len(warped)} raw_last_three_floats={dict(positions)}")
    print(f"final_ticks={parsed['body']['sim']['tick']} desync_ticks={parsed['body']['sim']['desync_ticks']}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("replay")
    inspect(parser.parse_args().replay)
