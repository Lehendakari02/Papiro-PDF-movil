#!/bin/bash
# The pieces of «Firmar con certificado» that have to be built for Android,
# since nobody publishes them: cryptography (with OpenSSL inside) and the part
# of cffi it needs (with libffi inside). The rest of pyHanko is Python alone.
#
#     bash android/firma/compilar.sh ARCH OUT      (x86_64 or arm64_v8a)
#
# OpenSSL goes inside, and not the one python-for-android makes for Python, so
# that it is the version cryptography was made for, and with its «legacy»
# part: many certificate files (.p12) are closed with old ciphers. Needs
# ANDROID_HOME with the NDK below, Rust and cibuildwheel.
set -euo pipefail
arch=$1
mkdir -p "$2"; out=$(cd "$2" && pwd)

OPENSSL=3.5.10
LIBFFI=3.5.2
CFFI=2.1.1
CRYPTOGRAPHY=51.0.1
# As the app (android/preparar_pyside.py). With less, the threads' variables
# go through a helper (__emutls_get_address) that Python's library only has
# when it is made for an Android before 10 as well: cffi did not load.
API=29
NDK=${ANDROID_NDK:-$ANDROID_HOME/ndk/27.3.13750724}  # the one Python for Android asks for

case $arch in
  x86_64) triple=x86_64-linux-android; target=android-x86_64 ;;
  arm64_v8a) triple=aarch64-linux-android; target=android-arm64 ;;
  *) echo "¿Qué procesador es $arch?"; exit 1 ;;
esac
if [ ! -d "$NDK" ]; then
  yes | "$ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager" "ndk;$(basename "$NDK")" > /dev/null
fi
tools=$NDK/toolchains/llvm/prebuilt/linux-x86_64/bin
work=$(mktemp -d); inside=$work/dentro
cd "$work"

# (With what its author says it is: a download cut short or changed stops here.)
bring() {
  curl -sSfL --retry 4 -o "$2" "$1"
  echo "$3  $2" | sha256sum -c -
  mkdir -p "${2%.tar.gz}" && tar xzf "$2" -C "${2%.tar.gz}" --strip-components 1
}
pypi() {
  python3 - "$1" "$2" <<'P'
import json, sys, urllib.request
data = json.load(urllib.request.urlopen(f"https://pypi.org/pypi/{sys.argv[1]}/{sys.argv[2]}/json"))
print(*next((u["url"], u["digests"]["sha256"]) for u in data["urls"] if u["filename"].endswith(".tar.gz")))
P
}
bring "https://github.com/openssl/openssl/releases/download/openssl-$OPENSSL/openssl-$OPENSSL.tar.gz" openssl.tar.gz \
      809c73022dfbda5dc7c6c6908cb838d59cbbace61c02f4e6b5cbf0b3c456ca03
bring "https://github.com/libffi/libffi/releases/download/v$LIBFFI/libffi-$LIBFFI.tar.gz" libffi.tar.gz \
      f3a3082a23b37c293a4fcd1053147b371f2ff91fa7ea1b2a52e335676bac82dc
read -r url sum <<< "$(pypi cffi $CFFI)"; bring "$url" cffi.tar.gz "$sum"
read -r url sum <<< "$(pypi cryptography $CRYPTOGRAPHY)"; bring "$url" cryptography.tar.gz "$sum"

echo "== OpenSSL $OPENSSL"
(cd openssl
 export ANDROID_NDK_ROOT=$NDK PATH="$tools:$PATH"
 ./Configure $target -D__ANDROID_API__=$API -fPIC --prefix="$inside" --libdir=lib \
   no-shared no-module enable-legacy no-tests no-apps no-docs no-engine no-ssl3 no-comp > configure.log
 make -j"$(nproc)" build_libs > make.log 2>&1 || { tail -40 make.log; exit 1; }
 make install_dev > /dev/null)

echo "== libffi $LIBFFI"
(cd libffi
 export CC=$tools/$triple$API-clang AR=$tools/llvm-ar RANLIB=$tools/llvm-ranlib
 ./configure --host=$triple --prefix="$inside" --libdir="$inside/lib" \
   --disable-shared --with-pic --disable-docs --disable-multi-os-directory > configure.log
 make -j"$(nproc)" install > make.log 2>&1 || { tail -40 make.log; exit 1; })
ls -la "$inside/lib"

# cffi looks for libffi where the computer has its own.
python3 - cffi/setup.py "$inside" <<'P'
import sys
file, inside = sys.argv[1:]
text = open(file, encoding="utf-8").read()
for old, new in (("libraries = ['ffi']", "libraries = []"),
                 ("sources = ['src/c/_cffi_backend.c']", "sources = ['src/c/_cffi_backend.c']\nos.environ['CFFI_FORCE_STATIC'] = " + repr(inside + "/lib/libffi.a")),
                 ("if __name__ == '__main__':", "include_dirs[:], library_dirs[:], libraries[:] = [" + repr(inside + "/include") + "], [], []\n\nif __name__ == '__main__':")):
    if text.count(old) != 1:
        raise SystemExit(f"El setup.py de cffi ha cambiado: {old}")
    text = text.replace(old, new)
open(file, "w", encoding="utf-8").write(text)
P

export CIBW_PLATFORM=android CIBW_ARCHS=$arch CIBW_BUILD="cp314-*" CIBW_BUILD_FRONTEND=build CIBW_BUILD_VERBOSITY=1 CIBW_ENVIRONMENT="ANDROID_API_LEVEL=$API"
echo "== cffi $CFFI"
cibuildwheel --output-dir "$out" cffi
echo "== cryptography $CRYPTOGRAPHY"
# Its build wants the folder of Python's modules (lib/python3.14) where
# cibuildwheel gives the one above it, and does not find Python.h.
python3 - cryptography/src/rust/cryptography-cffi/build.rs <<'P'
import sys
old, new = "let lib = Path::new(&lib_dir);", 'let lib = Path::new(&lib_dir).join("python3.14");'
text = open(sys.argv[1], encoding="utf-8").read()
if text.count(old) != 1:
    raise SystemExit(f"El build.rs de cryptography ha cambiado: {old}")
open(sys.argv[1], "w", encoding="utf-8").write(text.replace(old, new))
P
# And it asks for libpython3.so, which the app does not have: with the name of
# one pointing to the other, what it notes down is the app's, libpython3.14.so.
CIBW_ENVIRONMENT="ANDROID_API_LEVEL=$API OPENSSL_DIR=$inside OPENSSL_STATIC=1" \
CIBW_BEFORE_BUILD='ln -sf libpython3.14.so "$PYO3_CROSS_LIB_DIR/libpython3.so"' \
  cibuildwheel --output-dir "$out" cryptography

# Nothing of the computer, nor of another OpenSSL, is asked for when they load.
rm -rf mirar && mkdir mirar
for wheel in "$out"/*.whl; do unzip -q -o "$wheel" -d mirar; done
find mirar -name "*.so*" | while read -r library; do
  needed=$("$tools/llvm-readelf" -d "$library" | grep NEEDED | grep -oE "\[.*\]" | tr '\n' ' ')
  echo "$(basename "$library"): $(du -k "$library" | cut -f1) KB, pide $needed"
  if echo "$needed" | grep -E "ssl|crypto|ffi|libpython3.so" ; then echo "Pide una biblioteca que no va en la app"; exit 1; fi
done
[ "$(find mirar -name '_cffi_backend*.so' -o -name '_rust*.so' | wc -l)" = 2 ] || { echo "Falta una pieza"; exit 1; }
rm -rf "$work"
