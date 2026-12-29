#!/bin/bash
# The engine of «Traducir» for Android: CTranslate2 and SentencePiece, the two
# the desktop program uses, in one library of ours (papiro_traducir.cc) that
# asks for nothing but Android's own.
#
#     bash android/traducir/compilar.sh ARCH OUT      (x86_64, arm64_v8a or pc)
#
# «pc»: for this computer, to try it (android/traducir/probar.py). Needs
# ANDROID_HOME, and there the NDK of the app, CMake and make.
set -euo pipefail
arch=$1
mkdir -p "$2"; out=$(cd "$2" && pwd)
here=$(cd "$(dirname "$0")" && pwd)

# (By their commit: a tag can be moved, this cannot.)
CTRANSLATE2=270f605ba80d3c4dc5a73e6a40351420b3deab25    # 4.9.2, the desktop program's
SENTENCEPIECE=17d7580d6407802f85855d2cc9190634e2c95624  # 0.2.0: the last with its own small protobuf
NDK=${ANDROID_NDK:-${ANDROID_HOME:-}/ndk/28.2.13676358}

android() {  # android ABI: what CMake needs to build for it
  options=(-DCMAKE_TOOLCHAIN_FILE="$NDK/build/cmake/android.toolchain.cmake" -DANDROID_ABI="$1"
           -DANDROID_PLATFORM=android-28 -DANDROID_STL=c++_static)
  strip=$NDK/toolchains/llvm/prebuilt/linux-x86_64/bin
}
case $arch in
  x86_64) android x86_64 ;;
  arm64_v8a) android arm64-v8a ;;
  pc) options=() ;;
  *) echo "¿Qué procesador es $arch?"; exit 1 ;;
esac
if [ "$arch" != pc ] && [ ! -d "$NDK" ]; then
  yes | "$ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager" "ndk;$(basename "$NDK")" > /dev/null
fi
work=$(mktemp -d)
bring() {  # bring URL COMMIT FOLDER [the pieces of others it needs]
  git init -q "$work/$3"
  git -C "$work/$3" fetch -q --depth 1 "$1" "$2"
  git -C "$work/$3" checkout -q FETCH_HEAD
  [ "$(git -C "$work/$3" rev-parse HEAD)" = "$2" ]
  for piece in "${@:4}"; do git -C "$work/$3" submodule update -q --init --recursive --depth 1 "$piece"; done
}
bring https://github.com/OpenNMT/CTranslate2 $CTRANSLATE2 ctranslate2 third_party/ruy third_party/spdlog third_party/cpu_features
bring https://github.com/google/sentencepiece $SENTENCEPIECE sentencepiece

cmake -S "$here" -B "$work/hecho" -DCMAKE_BUILD_TYPE=Release \
  -DCTRANSLATE2="$work/ctranslate2" -DSENTENCEPIECE="$work/sentencepiece" "${options[@]}" > "$work/cmake.log" \
  || { cat "$work/cmake.log"; exit 1; }
make -C "$work/hecho" -j"$(nproc)" papiro_traducir > "$work/make.log" 2>&1 || { grep -E "error|Error|undefined" "$work/make.log" || tail -40 "$work/make.log"; exit 1; }
cp "$work/hecho/libpapiro_traducir.so" "$out/"
ls -la "$out"

if [ "$arch" != pc ]; then
  # Nothing that a phone does not have; pages of 16 KB, as new ones ask for.
  "$strip/llvm-readelf" -dW "$out/libpapiro_traducir.so" | sed -n 's/.*Shared library: \[\(.*\)\]/\1/p' | while read -r needs; do
    case $needs in liblog.so|libdl.so|libm.so|libc.so) ;; *) echo "Pide $needs"; exit 1 ;; esac
  done
  "$strip/llvm-readelf" -lW "$out/libpapiro_traducir.so" | awk '$1 == "LOAD" && $NF != "0x4000" { print "No es de páginas de 16 KB: " $0; bad = 1 } END { exit bad }'
fi
rm -rf "$work"
