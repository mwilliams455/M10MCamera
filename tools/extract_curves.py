#!/usr/bin/env python3
"""Rebuild the M10M contrast curves and their evidence manifest."""

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import struct

from firmware import FW_SHA, VERSION, digest, read_image, sections


B2Y = "IMG Calibration Data/data/calib/B2Y.bin"
PROFILES = {"low": "_CONTRAST:LOW", "standard": "_CONTRAST:MEDIUM", "high": "_CONTRAST:HIGH"}
GROUPS = 2048
STRIDE = 0xA90
REFERENCE = Path(__file__).resolve().parents[1] / "research" / "firmware.json"


@dataclass(frozen=True)
class Record:
    index: int
    kind: int
    keys: tuple
    offset: int
    data: memoryview


def calibration_records(section):
    _, magic, version, count, _ = struct.unpack_from("<5I", section)
    base = 20 + count * STRIDE
    if magic != 0xCA11BF11 or version != 1 or base > len(section):
        raise ValueError("invalid B2Y directory")
    for i in range(count):
        entry = 20 + i * STRIDE
        kind, rel, size, count_keys = struct.unpack_from("<4I", section, entry)
        start = base + rel
        if start + size > len(section) or 16 + 64 * count_keys > STRIDE:
            raise ValueError(f"invalid B2Y record {i}")
        keys = []
        for k in range(count_keys):
            pos = entry + 16 + 64 * k
            keys.append(bytes(section[pos:pos + 64]).split(b"\0", 1)[0].decode("ascii"))
        yield Record(i, kind, tuple(keys), start, section[start:start + size])


def select(records, kind, key):
    matches = [r for r in records if r.kind == kind and key in r.keys]
    if len(matches) != 1:
        raise ValueError(f"expected one record for id {kind:#x}, key {key!r}; got {len(matches)}")
    return matches[0]


def active_data(record, size):
    if len(record.data) != 2 * size or any(record.data[size:]):
        raise ValueError(f"unexpected extent or nonzero padding in B2Y record {record.index}")
    return record.data[:size]


def expand(deltas, anchors):
    if len(deltas) != GROUPS * 16 or len(anchors) != GROUPS * 2:
        raise ValueError("incorrect differential-gamma upload size")
    values = []
    for group, (anchor,) in enumerate(struct.iter_unpack("<H", anchors)):
        steps = deltas[group * 16:(group + 1) * 16]
        if steps[0] != 0:
            raise ValueError(f"unexpected first increment in group {group}")
        value = anchor
        for step in steps:
            value += step
            if value > 16383 or (values and value < values[-1]):
                raise ValueError(f"out-of-range or decreasing gamma at entry {len(values)}")
            values.append(value)
    if values[0] != 0 or values[-1] != 16383:
        raise ValueError("unexpected curve endpoints")
    return values


def evidence(record, active):
    return {"record": record.index, "id": hex(record.kind), "offset_in_b2y": hex(record.offset),
            "stored_bytes": len(record.data), "upload_bytes": len(active), "upload_sha256": digest(active)}


def recover(image):
    directory = list(sections(image))
    selected = {}
    for name in (B2Y, "IMG-System"):
        found = [s for s in directory if s.name == name]
        if len(found) != 1:
            raise ValueError(f"expected one section named {name}")
        selected[name] = found[0]
    records = list(calibration_records(selected[B2Y].data))
    metadata = {
        "model": "Leica M10 Monochrom", "firmware": VERSION, "firmware_sha256": FW_SHA,
        "comp_chunks": 8, "decoded_bytes": len(image), "decoded_sha256": digest(image),
        "section_count": len(directory), "sections": {
            name: {"index": s.index, "decoded_offset": hex(s.offset), "bytes": len(s.data),
                   "sha256": digest(s.data)} for name, s in selected.items()},
        "b2y_records": len(records), "tone_gain_bank_records": {
            hex(rid): sum(r.kind == rid for r in records) for rid in (0x19, 0x1A)},
        "tone_control_first_two_words": list(struct.unpack_from("<2I", select(records, 8, "").data)),
        "curves": {},
    }
    tables = {}
    for name, key in PROFILES.items():
        control = select(records, 0x0B, key)
        increments = select(records, 0x1C, key)
        anchors = select(records, 0x1D, key)
        steps = active_data(increments, GROUPS * 16)
        levels = active_data(anchors, GROUPS * 2)
        values = expand(steps, levels)
        tables[name] = struct.pack(f"<{len(values)}H", *values)
        metadata["curves"][name] = {
            "key": key, "control_record": control.index,
            "control_words": list(struct.unpack("<2I", control.data)),
            "increments": evidence(increments, steps), "anchors": evidence(anchors, levels),
            "entries": len(values), "curve_sha256": digest(tables[name]),
            "first_input_at_white": values.index(16383),
        }
    return metadata, tables


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="M10-M customer .FW or its verified decoded image")
    parser.add_argument("output", type=Path, help="local output directory")
    args = parser.parse_args()
    metadata, tables = recover(read_image(args.input))
    if json.loads(REFERENCE.read_text()) != metadata:
        raise ValueError("recovered curves or provenance differ from the checked-in reference")
    args.output.mkdir(parents=True, exist_ok=True)
    for name, data in tables.items():
        (args.output / f"{name}.u16le").write_bytes(data)
    (args.output / "firmware.json").write_text(json.dumps(metadata, indent=2) + "\n")
    print(f"Verified {len(tables)} M10M curves in {args.output}")


if __name__ == "__main__":
    main()
