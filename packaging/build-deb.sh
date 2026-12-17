#!/bin/sh
# Build dist/grok-bots_<version>_arm64.deb. Pure Python, so no cross compiler.
set -eu
cd "$(dirname "$0")/.."

sh -n packaging/setup-voice.sh
python3 src/grok_bots.py --self-test
mkdir -p screenshots assets dist
python3 src/grok_bots.py --dump-screenshots screenshots

VERSION=$(python3 -c 'import json; print(json.load(open("app-builder.json"))["version"])')
PKG=$(python3 -c 'import json; print(json.load(open("app-builder.json"))["package_name"])')
ARCH=arm64

STAGE=$(mktemp -d)
trap 'rm -rf "$STAGE"' EXIT

APP=usr/share/APPLaunch
install -d \
  "$STAGE/DEBIAN" \
  "$STAGE/$APP/bin" \
  "$STAGE/$APP/applications" \
  "$STAGE/$APP/share/images" \
  "$STAGE/$APP/share/grok-bots"

install -m 0644 src/grok_bots.py src/font.py src/bots.json "$STAGE/$APP/share/grok-bots/"
install -m 0644 assets/grok-bots.png "$STAGE/$APP/share/images/grok-bots.png"
install -m 0755 packaging/postinst "$STAGE/DEBIAN/postinst"
install -d "$STAGE/usr/share/grok-bots"
install -m 0755 packaging/setup-voice.sh "$STAGE/usr/share/grok-bots/setup-voice.sh"

cat > "$STAGE/$APP/bin/grok-bots" << 'EOF'
#!/bin/sh
# The setup script installs vosk into this venv. System python cannot see it.
VENV="$HOME/.local/share/grok-bots/venv/bin/python3"
if [ -x "$VENV" ]; then
  exec "$VENV" -u /usr/share/APPLaunch/share/grok-bots/grok_bots.py "$@"
fi
exec python3 -u /usr/share/APPLaunch/share/grok-bots/grok_bots.py "$@"
EOF
chmod 0755 "$STAGE/$APP/bin/grok-bots"

cat > "$STAGE/$APP/applications/grok-bots.desktop" << 'EOF'
[Desktop Entry]
Name=Grok Bots
Exec=/usr/share/APPLaunch/bin/grok-bots
Terminal=false
Sysplause=true
Icon=share/images/grok-bots.png
Type=Application
EOF

chmod 755 "$STAGE"
SIZE=$(du -sk "$STAGE/usr" | awk '{print $1}')
cat > "$STAGE/DEBIAN/control" << EOF
Package: ${PKG}
Version: ${VERSION}
Section: utils
Priority: optional
Architecture: ${ARCH}
Maintainer: pickcurious <pickcurious@users.noreply.github.com>
Depends: python3
Installed-Size: ${SIZE}
Description: Chat with your Grok bots on CardputerZero
 Posts a typed or dictated message to a Grok bot webhook and shows the reply.
 The bot reaches this device over Tailscale on port 47615.
EOF

DEB="dist/${PKG}_${VERSION}_${ARCH}.deb"
dpkg-deb --build --root-owner-group "$STAGE" "$DEB"

echo
echo "Built $DEB"
dpkg-deb -I "$DEB"
echo
dpkg-deb -c "$DEB"

python3 - "$DEB" << 'PY'
import io
import subprocess
import sys
import tarfile

deb = sys.argv[1]
info = subprocess.check_output(["dpkg-deb", "-I", deb], text=True)
listing = subprocess.check_output(["dpkg-deb", "-c", deb], text=True)
for field in ("Architecture: arm64", "Depends: python3", "Package: grok-bots", "Version: 0.3.4-1"):
    if field not in info:
        raise SystemExit("control missing " + field)
if "systemd" in listing:
    raise SystemExit("deb must not ship a systemd unit")
maintainer = subprocess.check_output(["dpkg-deb", "-f", deb, "Maintainer"], text=True)
if "pickcurious" not in maintainer:
    raise SystemExit("unexpected maintainer")
for path in (
    "./usr/share/APPLaunch/applications/grok-bots.desktop",
    "./usr/share/APPLaunch/bin/grok-bots",
    "./usr/share/APPLaunch/share/images/grok-bots.png",
    "./usr/share/APPLaunch/share/grok-bots/grok_bots.py",
    "./usr/share/APPLaunch/share/grok-bots/bots.json",
    "./usr/share/grok-bots/setup-voice.sh",
):
    if path not in listing:
        raise SystemExit("missing from deb: " + path)

data = tarfile.open(fileobj=io.BytesIO(subprocess.check_output(["dpkg-deb", "--fsys-tarfile", deb])))
entry = data.extractfile("./usr/share/APPLaunch/applications/grok-bots.desktop").read().decode()
for key in (
    "Name=Grok Bots",
    "Exec=/usr/share/APPLaunch/bin/grok-bots",
    "Terminal=false",
    "Sysplause=true",
    "Icon=share/images/grok-bots.png",
    "Type=Application",
):
    if key not in entry:
        raise SystemExit("desktop missing " + key)
if any(ch in entry for ch in "|&;<>`$"):
    raise SystemExit("desktop Exec is not launcher-safe")
mode = data.getmember("./usr/share/APPLaunch/bin/grok-bots").mode
if mode & 0o111 == 0:
    raise SystemExit("launcher is not executable")
launcher = data.extractfile("./usr/share/APPLaunch/bin/grok-bots").read().decode()
if ".local/share/grok-bots/venv/bin/python3" not in launcher:
    raise SystemExit("launcher does not use the voice venv")
setup = data.getmember("./usr/share/grok-bots/setup-voice.sh")
if setup.mode & 0o111 == 0:
    raise SystemExit("setup-voice.sh is not executable")
setup_text = data.extractfile("./usr/share/grok-bots/setup-voice.sh").read().decode()
if "vosk-model-small-en-us-0.15" not in setup_text or "alphacephei.com" not in setup_text:
    raise SystemExit("setup script is missing the model download")
if "SwapFree" not in setup_text:
    raise SystemExit("setup script ignores swap")
bots_text = data.extractfile("./usr/share/APPLaunch/share/grok-bots/bots.json").read().decode()
app_text = data.extractfile("./usr/share/APPLaunch/share/grok-bots/grok_bots.py").read().decode()
if '"webhook": ""' not in bots_text:
    raise SystemExit("packaged webhook is not empty")
for bad in ("api2." + "cursor.sh", "tail" + "9b82a6", "patrick" + "danton", "viper" + "26007", "automations/" + "webhook"):
    if bad in bots_text or bad in app_text or bad in entry or bad in info:
        raise SystemExit("personal string in package")

ctrl = tarfile.open(fileobj=io.BytesIO(subprocess.check_output(["dpkg-deb", "--ctrl-tarfile", deb])))
if "./postinst" not in ctrl.getnames():
    raise SystemExit("missing postinst")
print("package check ok")
PY
