#!/bin/bash
# Only for locally built files directly after inspection. Never invoke PID 1.
set -euo pipefail
d=$(mktemp -d)
trap 'rm -rf -- "$d"' EXIT
mkdir "$d/root" "$d/photos"
dd if=sd_update.img of="$d/root.img" bs=1024 skip=295712 count=32768 status=none
fakeroot debugfs -R "rdump / $d/root" "$d/root.img"
app=(qemu-arm -L "$d/root" "$d/root/usr/bin/litecam")
printf '0 0 0 0\n30 0 0 0\n50 1 0 0\n80 1 0 0\n100 0 0 1\n' |
    "${app[@]}" mock "$d/photos"
"${app[@]}" export "$d/photos" > "$d/copy.jpg"
cmp "$d/photos/00000001.jpg" "$d/copy.jpg"
python3 - "$d/copy.jpg" <<'PY'
import sys
from PIL import Image
with Image.open(sys.argv[1]) as img:
    img.load()
    if img.format != "JPEG" or img.size != (2592, 1944):
        raise ValueError("unexpected JPEG")
    print("ARM mock/export OK", img.size)
PY
