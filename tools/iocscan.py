#!/usr/bin/env python3
"""Search a dumped firmware tree for strings, also inside zip containers (apk, jar).

  iocscan.py <dir> <string> [<string> ...]

Prints, per string, the files that contain it as ASCII or UTF-16LE. A hit shows where a
string is stored, not which process uses it. Strings that are obfuscated or built at
runtime are not found.
"""
import sys, os, zipfile, io, re, collections
root, needles = sys.argv[1], [n.encode() for n in sys.argv[2:]]
hits = collections.defaultdict(set)
def scan(data, label):
    for n in needles:
        if n in data or n.decode().encode("utf-16le") in data:
            hits[n.decode()].add(label)
def walk_zip(data, label, depth=0):
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except Exception:
        return
    for i in z.infolist():
        try: d = z.read(i)
        except Exception: continue
        scan(d, label)
        if depth < 2 and d[:2] == b"PK": walk_zip(d, label, depth + 1)
for dp, _, fs in os.walk(root):
    for fn in fs:
        p = os.path.join(dp, fn)
        if os.path.islink(p) or not os.path.isfile(p): continue
        data = open(p, "rb").read()
        label = os.path.relpath(p, root)
        scan(data, label)
        if data[:2] == b"PK": walk_zip(data, label)
for n in [x.decode() for x in needles]:
    print("--", n, "(%d files)" % len(hits[n]))
    for l in sorted(hits[n]): print("    ", l)
