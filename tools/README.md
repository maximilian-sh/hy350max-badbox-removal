# Tools

Small Python 3 scripts (standard library only) used to check the claims in this repo
against the vendor image. All three were run on the image with sha256
`e6ca3607cbddc5e6b2cbeaa6702692b723d2dd7a4632895cfef1dc5820fd4441`
(`Projector_20260113.184230`) and on no other image.

| Script | What it does | Tested |
|---|---|---|
| `awimg.py` | list / extract / verify / replace / repack an Allwinner `IMAGEWTY` image | stock → stock repack is byte-identical; all 13 `V*.fex` checksums reproduced; rebuilt image passes `verify`. **Not flashed to a device.** |
| `lpdump.py` | print the partitions and extents of a raw `super` image, extract one partition | offsets match the table in the main README |
| `iocscan.py` | search a dumped file tree for strings, also inside APKs and jars | used for the "where are the hostnames" notes in the main README |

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
