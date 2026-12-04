#!/usr/bin/env python3
"""Trace M10M contrast, toning, sharpness or lens shading in the supplied image processor firmware."""

import argparse
from pathlib import Path
import struct

from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB
from capstone.arm import ARM_OP_MEM, ARM_REG_PC
from extract_curves import B2Y, calibration_records
from firmware import read_image, sections


# The first four bytes of the IMG section precede code mapped at 0x42000000.
IMAGE_BASE = 0x42000000 - 4
GAMMA = (
    ("contrast key writers", 0x42150E1A, 0x42150E3E),
    ("differential gamma selector", 0x42153980, 0x42153A42),
    ("gamma enables", 0x420D16C0, 0x420D16FC),
    ("increment upload", 0x420D1720, 0x420D173E),
    ("anchor upload", 0x420D1768, 0x420D1786),
)
STAGES = {
    "gamma": GAMMA,
    "toning": (
        ("hue key writers", 0x42151594, 0x421515CC),
        ("strength key writers", 0x421515EC, 0x42151616),
        ("combined key, record lookup and hardware setup", 0x421535C2, 0x4215360E),
        ("two fields packed into the colour-difference register", 0x420D0ABA, 0x420D0AE4),
    ),
    "sharpness": (
        ("high-frequency edge record selection", 0x42153BEE, 0x42153C02),
        ("low-frequency edge record selection", 0x42153EC6, 0x42153EDA),
    ),
    "shading": (
        ("full-frame grid dimensions and aperture count", 0x420B0F3A, 0x420B0FC6),
        ("focal length, focus position and soft factor", 0x420B101A, 0x420B10DC),
        ("full-frame enable, aperture threshold and end behaviour", 0x420EB20A, 0x420EB2A6),
        ("selected full-frame map", 0x420EB42C, 0x420EB46C),
        ("lens-correction data loader", 0x420F18F6, 0x420F1916),
    ),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--stage", choices=STAGES, default="gamma")
    args = parser.parse_args()
    directory = {s.name: s.data for s in sections(read_image(args.input)) if s.name in (B2Y, "IMG-System")}
    code = directory["IMG-System"]
    if args.stage == "toning":
        print("B2Y type 0x18 | index | key | signed words +0x70, +0x74")
        for record in calibration_records(directory[B2Y]):
            if record.kind == 0x18:
                first, second = struct.unpack_from("<2i", record.data, 0x70)
                print(f"  {record.index}  {', '.join(record.keys)}  {first:+d}, {second:+d}")
    engine = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
    engine.detail = True
    for name, start, end in STAGES[args.stage]:
        print(name)
        for ins in engine.disasm(bytes(code[start - IMAGE_BASE:end - IMAGE_BASE]), start):
            pc = (ins.address + 4) & ~3
            annotation = ""
            if ins.mnemonic == "adr":
                offset = pc + ins.operands[1].imm - IMAGE_BASE
                literal = bytes(code[offset:offset + 64]).split(b"\0", 1)[0]
                if literal and all(32 <= v < 127 for v in literal):
                    annotation = f"  {literal.decode()!r}"
            elif ins.mnemonic == "ldr":
                source = ins.operands[1]
                if source.type == ARM_OP_MEM and source.mem.base == ARM_REG_PC:
                    word, = struct.unpack_from("<I", code, pc + source.mem.disp - IMAGE_BASE)
                    annotation = f"  -> {word:#010x}"
            print(f"  {ins.address:#010x}  {ins.mnemonic:6s} {ins.op_str}{annotation}")


if __name__ == "__main__":
    main()
