#!/usr/bin/env python3
"""Minimal Android LP (super) metadata dumper / partition extractor for a RAW super image.
usage: lpdump.py super.raw            -> print partitions + extents
       lpdump.py super.raw NAME OUT   -> extract partition NAME to OUT
"""
import struct, sys

def main():
    path = sys.argv[1]
    f = open(path, "rb")
    f.seek(4096)
    geo = f.read(4096)
    magic, ssize = struct.unpack_from("<II", geo, 0)
    assert magic == 0x616C4467, "bad geometry magic %x" % magic
    max_size, slots, lbs = struct.unpack_from("<III", geo, 40)
    print("geometry: metadata_max_size=%d slots=%d logical_block_size=%d" % (max_size, slots, lbs))
    f.seek(4096 * 3)
    hdr = f.read(256)
    hmagic, major, minor, hsize = struct.unpack_from("<IHHI", hdr, 0)
    assert hmagic == 0x414C5030, "bad header magic %x" % hmagic
    tables_size = struct.unpack_from("<I", hdr, 44)[0]
    desc = struct.unpack_from("<12I", hdr, 80)
    p_off, p_num, p_es, e_off, e_num, e_es, g_off, g_num, g_es, b_off, b_num, b_es = desc
    print("header v%d.%d header_size=%d tables_size=%d" % (major, minor, hsize, tables_size))
    f.seek(4096 * 3 + hsize)
    tables = f.read(tables_size)
    extents = []
    for i in range(e_num):
        ns, ttype, tdata, tsrc = struct.unpack_from("<QIQI", tables, e_off + i * e_es)
        extents.append((ns, ttype, tdata, tsrc))
    parts = {}
    for i in range(p_num):
        o = p_off + i * p_es
        name = tables[o:o + 36].rstrip(b"\0").decode()
        attrs, first, num, grp = struct.unpack_from("<IIII", tables, o + 36)
        ex = extents[first:first + num]
        parts[name] = ex
        size = sum(e[0] for e in ex) * 512
        print("partition %-16s attrs=%#x size=%d extents=%d" % (name, attrs, size, num))
        for ns, ttype, tdata, tsrc in ex:
            print("    type=%d sectors=%d start_sector=%d offset=%#x (%g MiB) bytes=%d" %
                  (ttype, ns, tdata, tdata * 512, tdata * 512 / 1048576, ns * 512))
    if len(sys.argv) == 4:
        name, out = sys.argv[2], sys.argv[3]
        with open(out, "wb") as o:
            for ns, ttype, tdata, tsrc in parts[name]:
                assert ttype == 0, "non-linear extent"
                f.seek(tdata * 512)
                left = ns * 512
                while left:
                    buf = f.read(min(left, 1 << 24))
                    assert buf
                    o.write(buf)
                    left -= len(buf)
        print("extracted", name, "->", out)

main()
