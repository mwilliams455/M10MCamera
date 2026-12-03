#!/usr/bin/env python3
"""Print the image-processing instructions behind the M10M gamma record selection."""

import argparse
from pathlib import Path
import struct

from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB
from capstone.arm import ARM_OP_MEM, ARM_REG_PC
from firmware import read_image, sections


# The first four bytes of the IMG section precede code mapped at 0x42000000.
IMAGE_BASE = 0x42000000 - 4
RANGES = (
    ("contrast key writers", 0x42150E1A, 0x42150E3E),
    ("differential gamma selector", 0x42153980, 0x42153A42),
    ("gamma enables", 0x420D16C0, 0x420D16FC),
    ("increment upload", 0x420D1720, 0x420D173E),
    ("anchor upload", 0x420D1768, 0x420D1786),
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    args = parser.parse_args()
    code = next(s.data for s in sections(read_image(args.input)) if s.name == "IMG-System")
    engine = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
    engine.detail = True
    for name, start, end in RANGES:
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
