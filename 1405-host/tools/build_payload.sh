#!/usr/bin/env bash
# Build the ps4-hen kpayload for FW 14.05 without make.
# Needs LLVM clang + lld (or the ps4-payload-sdk). Use: bash tools/build_payload.sh
#
# It first runs the two anti-drift guards and stops if either fails:
#   tools/stub_vs_catalog.py  WebKit stub vs the 14.05 catalog
#   tools/kernel_rva_guard.py kernel RVAs vs the 14.05 and 14.04 sources
# Then it checks that each guard rule still matches its second copy in
# guards_1405.js (tools/guard_parity_test.py). That test needs node; when node
# is missing, the step is skipped with a message so the build can continue.
set -e

cd "$(dirname "$0")/.."
echo "== guard: WebKit stub vs 14.05 catalog"
python3 tools/stub_vs_catalog.py || { echo "BUILD STOPPED: WebKit offsets drifted"; exit 1; }
echo "== guard: kernel RVAs"
python3 tools/kernel_rva_guard.py || { echo "BUILD STOPPED: kernel RVA problem"; exit 1; }

if command -v node >/dev/null 2>&1; then
  echo "== guard: rule parity (page rules vs tool rules)"
  python3 tools/guard_parity_test.py || { echo "BUILD STOPPED: the two copies of a guard rule disagree"; exit 1; }
else
  echo "== guard: rule parity SKIPPED -- node not found, so the rules in"
  echo "   guards_1405.js were not compared with the Python tools."
fi

echo "== guards passed, building payload"
cd kpayload

CC="${CC:-/c/Program Files/LLVM/bin/clang.exe}"
if [ ! -f "$CC" ]; then CC="$(command -v clang)"; fi
TARGET="--target=x86_64-pc-freebsd12-elf"

CFLAGS="-Iinclude -I../../PS4Toolchain/include -Os -std=gnu11 -fno-builtin \
 -nostartfiles -nostdlib -Wall $TARGET \
 -march=btver2 -mtune=btver2 -m64 -mabi=sysv -mcmodel=small -fpie"
LFLAGS="-fuse-ld=lld -Xlinker -T -Xlinker linker.x -Xlinker -Map=kpayload.map -Wl,--build-id=none"

rm -rf build kpayload.bin temp.t temp.u
mkdir -p build

find source -name '*.c' -type f | while read -r f; do
  o="build/${f#source/}"; o="${o%.c}.o"
  mkdir -p "$(dirname "$o")"
  "$CC" -c -o "$o" "$f" $CFLAGS
done

"$CC" $(find build -name '*.o') -o temp.t $CFLAGS $LFLAGS
objcopy -R .payload_bss temp.t temp.u
objcopy -O binary temp.u kpayload.bin
rm -f temp.t temp.u
ls -l kpayload.bin
