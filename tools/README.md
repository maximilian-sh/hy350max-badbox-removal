# Tools

Small Python 3 scripts (standard library only) used to check the claims in this repo
against the vendor image. They were run on two vendor images and on no others: HY350 Max, sha256
`e6ca3607cbddc5e6b2cbeaa6702692b723d2dd7a4632895cfef1dc5820fd4441`, and HY300 Max, sha256
`6801f9fe0c3602bcaa823d8e7b2e53baf0d1616a8ea0a5970c06163d252b3151`. The `awimg.py`
byte-identical repack was checked on both; the rebuild with replaced files only on the
first.

A replacement that is not larger than the file it replaces keeps the original slot: no
other file moves and the image size does not change. That is what the author's original
tool did, and it is the only case covered by the byte-for-byte comparison above.

| Script | What it does | Tested |
|---|---|---|
| `awimg.py` | list / extract / verify / replace / repack an Allwinner `IMAGEWTY` image | stock → stock repack is byte-identical; all 13 `V*.fex` checksums reproduced; with the author's original inputs it reproduces byte for byte the image the author flashed in June 2026 (sha256 `8e326445…29da17`). No image written by this script itself has been flashed. |
| `lpdump.py` | print the partitions and extents of a raw `super` image, extract one partition | offsets match the table in the main README |
| `iocscan.py` | search a dumped file tree for strings, also inside APKs and jars | used for the "where are the hostnames" notes in the main README |
| `analyze.sh` | runs the three scripts plus `debugfs`, `aapt` and `apksigner` and writes a Markdown report for one image | run on the HY350 Max and HY300 Max vendor images; output is in [`devices/`](../devices/) |

## Reproducing the checks

Needs `simg2img` (android-tools / `simg2img`), `debugfs` (e2fsprogs) and `apksigner`
(Android build-tools).

```bash
shasum -a 256 update.img
./awimg.py verify  update.img                 # 13 x OK
./awimg.py repack  update.img copy.img && cmp update.img copy.img
./awimg.py extract update.img unpacked/

simg2img unpacked/super.fex super.raw
./lpdump.py super.raw                         # partition offsets
./lpdump.py super.raw product_a product_a.img
./lpdump.py super.raw system_a  system_a.img

debugfs -R "dump /priv-app/Tubesky/Tubesky.apk Tubesky.apk" product_a.img
apksigner verify --print-certs -v Tubesky.apk

mkdir product && debugfs -R "rdump / product" product_a.img
./iocscan.py product aodintech triplesai
```

`lpdump.py` only reads images whose partitions are single linear extents, which is the
case for this image. To write a modified partition back, `dd` it to the offset that
`lpdump.py` prints (see the main README).
