"""Read the supplied M10 Monochrom 5.26.35.51 customer update."""

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import struct


VERSION = "5.26.35.51"
FW_SHA = "ddff1ae142e74b45a539dc689d1ae0ddf930448747d7314223c05559d6553efd"
IMAGE_SHA = "d0ed5c13d8d0e97e9c8daffc9788c461ba2c1238151106bd0330cc32b82315ba"
COMP = 0x38


def digest(data):
    return sha256(data).hexdigest()


def u32(data, offset):
    return struct.unpack_from("<I", data, offset)[0]


def symbol_table(alphabet):
    # COMP uses a prefix for the width, then a signed JPEG-style magnitude.
    codes = {"00": 6, "01": 7, "100": 1, "101": 5, "1100": 0,
             "1101": 2, "1110": 4, "11110": 3, "11111": 8}
    lookahead = [(-1, 0)] * 8192
    for prefix, width in codes.items():
        used = len(prefix) + width
        repeats = 1 << (13 - used)
        for magnitude in range(1 << width):
            signed = magnitude
            if width and magnitude < (1 << (width - 1)):
                signed -= (1 << width) - 1
            if -128 <= signed <= 127:
                start = ((int(prefix, 2) << width) + magnitude) * repeats
                lookahead[start:start + repeats] = [(alphabet[signed + 128], used)] * repeats
    return lookahead


def decode_chunk(data, output_size, lookup):
    # Two zero bytes allow a full lookahead at the last real code. They cannot
    # contribute any consumed bits to an accepted decode.
    padded = bytes(data) + bytes(2)
    out = bytearray(output_size)
    position = bits = buffer = 0
    for i in range(output_size):
        while bits < 13:
            if position >= len(padded):
                raise ValueError("truncated COMP bitstream")
            buffer = (buffer << 8) | padded[position]
            bits += 8
            position += 1
        value, used = lookup[buffer >> (bits - 13)]
        if not used:
            raise ValueError("invalid COMP symbol")
        out[i] = value
        bits -= used
        buffer &= (1 << bits) - 1
    if position * 8 - bits > len(data) * 8:
        raise ValueError("truncated final COMP symbol")
    return out


def read_image(path: Path):
    source = path.read_bytes()
    fingerprint = digest(source)
    if fingerprint == IMAGE_SHA:
        return source
    if fingerprint != FW_SHA:
        raise ValueError(f"unrecognised firmware SHA-256 {fingerprint} for M10-M {VERSION}")
    if source[COMP:COMP + 4] != b"COMP" or u32(source, COMP + 12) != len(source) - COMP:
        raise ValueError("invalid COMP header")
    alphabet = source[COMP + 0x54:COMP + 0x154]
    if len(set(alphabet)) != 256 or alphabet[128] != 0:
        raise ValueError("invalid COMP alphabet")
    lookup = symbol_table(alphabet)
    count = u32(source, COMP + 0x158)
    directory = COMP + u32(source, COMP + 8)
    cursor = directory + count * 16
    image = bytearray()
    for i in range(count):
        _, offset, packed, size = struct.unpack_from("<4I", source, directory + i * 16)
        if COMP + offset != cursor or cursor + packed > len(source):
            raise ValueError(f"invalid COMP extent for chunk {i}")
        image.extend(decode_chunk(memoryview(source)[cursor:cursor + packed], size, lookup))
        cursor += packed
    if cursor != len(source) or len(image) != u32(source, COMP + 16) or digest(image) != IMAGE_SHA:
        raise ValueError("decoded image failed verification")
    return image


@dataclass(frozen=True)
class Section:
    index: int
    name: str
    offset: int
    data: memoryview


def sections(image):
    count, size, table = struct.unpack_from("<3I", image, 0x14)
    body = table + size
    if not count or size % count or size // count < 132 or body > len(image):
        raise ValueError("invalid section directory")
    view = memoryview(image)
    for i in range(count):
        entry = table + i * (size // count)
        offset, length = struct.unpack_from("<2I", view, entry + 0x18)
        name = bytes(view[entry + 52:entry + 132]).split(b"\0", 1)[0].decode("ascii")
        start = body + offset
        if start + length > len(image):
            raise ValueError(f"section {i} outside image")
        yield Section(i, name, start, view[start:start + length])
