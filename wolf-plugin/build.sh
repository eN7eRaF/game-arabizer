#!/bin/sh
# البناء: wolf-plugin/build.sh [مجلد الناتج]. يحتاج mingw-w64 (i686). الناتج نفسه من المصدر نفسه (بلا وقت داخله).
set -e
here=$(cd "$(dirname "$0")" && pwd)
out=${1:-$here/out}
cc=i686-w64-mingw32-gcc
mkdir -p "$out/gen"
python3 "$here/tools/gen.py" "$out/gen"
flags="-Os -Wall -Wextra -Werror -Wno-cast-function-type -static-libgcc -s -Wl,--no-insert-timestamp,--disable-auto-image-base"
$cc $flags -shared -I"$out/gen" -o "$out/winmm.dll" "$here"/src/*.c "$out/gen/proxy.s" "$out/gen/winmm.def" \
    -Wl,--enable-stdcall-fixup -lgdi32 -lws2_32
# اللعبة الوهمية: محرك 2.24، ومحرك 2.20، ومحرك 2.255 وما بعده، ومحرك لا نعرفه
$cc $flags -o "$out/fake224.exe" "$here/test/fake_wolf.c" -lgdi32 -lwinmm
$cc $flags -DARGS=0x14 -o "$out/fake220.exe" "$here/test/fake_wolf.c" -lgdi32 -lwinmm
$cc $flags -DCHECKED -o "$out/fake2255.exe" "$here/test/fake_wolf.c" -lgdi32 -lwinmm
$cc $flags -DUNKNOWN -o "$out/fakeold.exe" "$here/test/fake_wolf.c" -lgdi32 -lwinmm
ls -l "$out"
