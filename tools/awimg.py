#!/usr/bin/env python3
"""Allwinner IMAGEWTY (un)packer for the Magcubic HY350 Max vendor image.

  awimg.py list    <image>
  awimg.py extract <image> <outdir>
  awimg.py verify  <image>
  awimg.py replace <image> <name> <new_file> <out_image>
  awimg.py repack  <image> <out_image> [name=new_file ...]

Written against the vendor image with sha256
e6ca3607cbddc5e6b2cbeaa6702692b723d2dd7a4632895cfef1dc5820fd4441
(Projector_20260113.184230). Tested on that image only:

  * `repack` without replacements reproduces the image byte for byte
  * `verify` reproduces all 13 V*.fex checksums
  * an image rebuilt with super.fex, vbmeta.fex and sunxi_version.fex replaced
    passes `verify` and extracts back to the replaced files

A replacement that is not larger than the original keeps the original slot, so no other
file moves and the image size stays the same. A larger replacement moves the files
after it.

  * given the author's original inputs (cleaned super.fex, patched vbmeta.fex, bumped
    sunxi_version.fex) it reproduces, byte for byte, the image the author built with
    the original tool in June 2026 and flashed (sha256 8e326445...29da17)

No image has been flashed that was written by this tool itself. The case where a
replacement is larger than the original has not been flashed by anyone.

Layout, as read from that image (fields this tool does not need are copied verbatim):

  0x000   1024-byte image header; file count is the u32 at 0x3c
  0x400   one 1024-byte entry per file:
            +0x008 maintype[8]     +0x010 subtype[16]   +0x024 filename[256]
            +0x124 stored length   +0x12c real length   +0x134 offset   (u64 each)
  data    each file starts on a 1024-byte boundary; the stored length is the real
          length plus vendor padding

A file named V<name> (or v<name>) holds the checksum of <name>: the sum of its
32-bit little-endian words, zero padded, mod 2^32.
"""
import os
import struct
import sys

ENTRY = 1024
CHUNK = 1 << 24


def read_entries(f):
    f.seek(0)
    head = f.read(ENTRY)
    if head[:8] != b"IMAGEWTY":
        sys.exit("not an IMAGEWTY image")
    count = struct.unpack_from("<I", head, 0x3C)[0]
    entries = []
    for index in range(count):
        raw = f.read(ENTRY)
        stored, real, offset = struct.unpack_from("<QQQ", raw, 0x124)
        entries.append({
            "index": index,
            "raw": raw,
            "name": raw[0x24:0x124].split(b"\0")[0].decode(),
            "maintype": raw[8:16].decode(errors="replace"),
            "subtype": raw[16:32].decode(errors="replace"),
            "stored": stored,
            "real": real,
            "offset": offset,
        })
    return head, entries


def read_span(f, offset, length):
    f.seek(offset)
    while length:
        buf = f.read(min(CHUNK, length))
        if not buf:
            sys.exit("unexpected end of image")
        length -= len(buf)
        yield buf


def read_file(path):
    with open(path, "rb") as f:
        while True:
            buf = f.read(CHUNK)
            if not buf:
                return
            yield buf


def checksum(blocks):
    total, tail = 0, b""
    for buf in blocks:
        buf = tail + buf
        cut = len(buf) & ~3
        tail = buf[cut:]
        if cut:
            total = (total + sum(struct.unpack("<%dI" % (cut // 4), buf[:cut]))) & 0xFFFFFFFF
    if tail:
        total = (total + struct.unpack("<I", tail.ljust(4, b"\0"))[0]) & 0xFFFFFFFF
    return total


def checksum_partner(entry, by_name):
    """Return the entry whose checksum `entry` holds, or None."""
    name = entry["name"]
    if name[:1] not in ("V", "v"):
        return None
    return by_name.get(name[1:]) or by_name.get(name[1:].lower())


def cmd_list(image):
    with open(image, "rb") as f:
        _, entries = read_entries(f)
    print("%d files, %d bytes" % (len(entries), os.path.getsize(image)))
    for e in entries:
        print("%2d %-8s %-16s %-24s offset=%#11x stored=%11d real=%11d" % (
            e["index"], e["maintype"], e["subtype"], e["name"], e["offset"], e["stored"], e["real"]))


def cmd_extract(image, outdir):
    os.makedirs(outdir, exist_ok=True)
    with open(image, "rb") as f:
        _, entries = read_entries(f)
        for e in entries:
            with open(os.path.join(outdir, e["name"]), "wb") as out:
                for buf in read_span(f, e["offset"], e["real"]):
                    out.write(buf)
    print("extracted %d files to %s" % (len(entries), outdir))


def cmd_verify(image):
    ok = True
    with open(image, "rb") as f:
        _, entries = read_entries(f)
        by_name = {e["name"]: e for e in entries}
        for e in entries:
            partner = checksum_partner(e, by_name)
            if not partner:
                continue
            f.seek(e["offset"])
            stored = struct.unpack("<I", f.read(4))[0]
            computed = checksum(read_span(f, partner["offset"], partner["real"]))
            ok &= stored == computed
            print("%s %-22s stored=%08x  %s computed=%08x" % (
                "OK " if stored == computed else "BAD", e["name"], stored, partner["name"], computed))
    return ok


def cmd_repack(image, out_image, replacements):
    with open(image, "rb") as f:
        head, entries = read_entries(f)
        by_name = {e["name"]: e for e in entries}
        for name in replacements:
            if name not in by_name:
                sys.exit("no file named %r in the image (see `list`)" % name)

        new_checksums = {}
        for e in entries:
            partner = checksum_partner(e, by_name)
            if partner and partner["name"] in replacements:
                new_checksums[e["name"]] = struct.pack(
                    "<I", checksum(read_file(replacements[partner["name"]])))

        ordered = sorted(entries, key=lambda e: e["offset"])
        placed = {}
        with open(out_image, "wb") as out:
            out.write(head)
            position = ordered[0]["offset"]
            shifted = False
            for e in ordered:
                # Files keep their original offset unless an earlier replacement grew.
                position = (position + 1023) & ~1023 if shifted else e["offset"]
                out.seek(position)
                if e["name"] in replacements:
                    real = 0
                    for buf in read_file(replacements[e["name"]]):
                        out.write(buf)
                        real += len(buf)
                    if real <= e["stored"]:
                        stored = e["stored"]          # fits: keep the original slot
                    else:
                        stored = (real + 15) & ~15    # grew: later files move
                        shifted = True
                    out.write(b"\0" * (stored - real))
                else:
                    real, stored = e["real"], e["stored"]
                    skip = 0
                    if e["name"] in new_checksums:
                        out.write(new_checksums[e["name"]])
                        skip = 4
                    # copy the stored span, vendor padding included
                    for buf in read_span(f, e["offset"] + skip, stored - skip):
                        out.write(buf)
                placed[e["name"]] = (stored, real, position)
                position += stored
            out.truncate(position)
            for e in entries:
                raw = bytearray(e["raw"])
                struct.pack_into("<QQQ", raw, 0x124, *placed[e["name"]])
                out.seek(ENTRY * (1 + e["index"]))
                out.write(raw)
    print("wrote %s (%d bytes)" % (out_image, position))


def main(argv):
    if len(argv) == 2 and argv[0] == "list":
        cmd_list(argv[1])
    elif len(argv) == 3 and argv[0] == "extract":
        cmd_extract(argv[1], argv[2])
    elif len(argv) == 2 and argv[0] == "verify":
        sys.exit(0 if cmd_verify(argv[1]) else 1)
    elif len(argv) == 5 and argv[0] == "replace":
        cmd_repack(argv[1], argv[4], {argv[2]: argv[3]})
    elif len(argv) >= 3 and argv[0] == "repack":
        cmd_repack(argv[1], argv[2], dict(a.split("=", 1) for a in argv[3:]))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
