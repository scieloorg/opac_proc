#!/bin/sh
set -eu

# Apply Debian package operations to the shell-less DHI filesystem.
root=/runtime
case "$(dpkg --print-architecture)" in
    amd64) hash=ffc824ffcf0031d997987da0fcca9991bf0e58b650e96f7f1625bef18d1ebfb0
           snapshot=3497aa47974951a3d9385beb9bd7f4559a13a4f5 ;;
    arm64) hash=3c075144b1c8826fc73139fa69d2ed1f85d592d6fafc508d89a85bd157866d11
           snapshot=3b7ea08c121a1dd079ebb5e8ee6729fbdbf6a2ad ;;
    *) echo "Unsupported SQLite package architecture" >&2; exit 1 ;;
esac
python -c 'import sys, urllib.request; urllib.request.urlretrieve(sys.argv[1], "/tmp/sqlite.deb")' \
    "https://snapshot.debian.org/file/$snapshot"
echo "$hash  /tmp/sqlite.deb" | sha256sum -c -
# python-3.11 is a convenience package for IDLE/pydoc which requires pip wheels.
dpkg --root="$root" --purge python3-pip python3-pip-whl python3-setuptools \
    python3-setuptools-whl python3-wheel python3-wheel-whl python-3.11
dpkg --root="$root" --install /tmp/sqlite.deb
# status.d mirrors dpkg status in DHI; regenerate it after the real transactions.
for control in "$root"/var/lib/dpkg/status.d/*; do
    pkg=${control##*/}
    if dpkg-query --root="$root" -s "$pkg" > /tmp/control; then
        cp /tmp/control "$control"
    else
        rm "$control"
    fi
done
