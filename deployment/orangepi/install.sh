#!/usr/bin/env sh
set -eu

usage() {
  echo "Usage: $0 [--source DIR] [--prefix DIR] [--user USER] [--backup DIR] [--apply]"
}

SOURCE=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
PREFIX=/opt/embodied-plotter-agent
SERVICE_USER=""
BACKUP=""
APPLY=false
while [ "$#" -gt 0 ]; do
  case "$1" in
    --source) SOURCE=$(CDPATH= cd -- "${2:?missing source}" && pwd); shift 2 ;;
    --prefix) PREFIX=${2:?missing prefix}; shift 2 ;;
    --user) SERVICE_USER=${2:?missing user}; shift 2 ;;
    --backup) BACKUP=${2:?missing backup}; shift 2 ;;
    --apply) APPLY=true; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown argument: $1" >&2; usage >&2; exit 2 ;;
  esac
done

case "$PREFIX" in /opt/*|/srv/*|/home/*) : ;; *) echo "Prefix must be under /opt, /srv, or /home" >&2; exit 1 ;; esac
[ -f "$SOURCE/pyproject.toml" ] && [ -f "$SOURCE/run_demo.sh" ] || { echo "Source directory is not the project root" >&2; exit 1; }

if [ -z "$SERVICE_USER" ]; then
  SERVICE_USER=$(systemctl show -p User --value klipper.service 2>/dev/null || true)
  [ -n "$SERVICE_USER" ] || SERVICE_USER=${SUDO_USER:-$(id -un)}
fi
id "$SERVICE_USER" >/dev/null 2>&1 || { echo "Detected service user does not exist: $SERVICE_USER" >&2; exit 1; }

package_manager=none
for candidate in apt-get dnf yum pacman zypper apk; do
  if command -v "$candidate" >/dev/null 2>&1; then package_manager=$candidate; break; fi
done
python_bin=$(command -v python3 || true)
[ -n "$python_bin" ] || { echo "python3 is required" >&2; exit 1; }
python_version=$($python_bin -c 'import sys; print("%d.%d.%d" % sys.version_info[:3])')
$python_bin -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)' || { echo "Python >=3.10 is required; 3.11+ is recommended" >&2; exit 1; }

echo "Detected OS: $(. /etc/os-release 2>/dev/null; echo "${PRETTY_NAME:-unknown}")"
echo "Detected architecture: $(uname -m)"
echo "Detected package manager: $package_manager"
echo "Detected Python: $python_version ($python_bin)"
echo "Detected service user: $SERVICE_USER"
echo "Existing Klipper unit: $(systemctl is-active klipper.service 2>/dev/null || echo not-found)"
echo "Existing Moonraker unit: $(systemctl is-active moonraker.service 2>/dev/null || echo not-found)"
echo "Install prefix: $PREFIX"
if [ "$APPLY" != true ]; then echo "DRY RUN — no files or packages changed"; exit 0; fi
[ "$(id -u)" -eq 0 ] || { echo "--apply requires root" >&2; exit 1; }
command -v rsync >/dev/null 2>&1 || { echo "rsync is required for an apply install; install it with the detected package manager" >&2; exit 1; }

timestamp=$(date -u +%Y%m%dT%H%M%SZ)
[ -n "$BACKUP" ] || BACKUP="/var/backups/embodied-plotter-agent/orangepi-$timestamp"
case "$BACKUP" in /var/backups/*|/home/*) : ;; *) echo "Unsafe backup path: $BACKUP" >&2; exit 1 ;; esac
[ ! -e "$BACKUP" ] || { echo "Backup path already exists: $BACKUP" >&2; exit 1; }
umask 077
mkdir -p "$BACKUP/files" "$BACKUP/inventory"
if [ -d "$PREFIX" ]; then cp -a "$PREFIX" "$BACKUP/files/previous-prefix"; fi
for unit in plotter-agent.service plotter-vision.service plotter-camera.service; do
  fragment=$(systemctl show -p FragmentPath --value "$unit" 2>/dev/null || true)
  [ -n "$fragment" ] && [ -f "$fragment" ] && cp -a "$fragment" "$BACKUP/files/$unit" || true
  printf '%s\t%s\t%s\n' "$unit" "$(systemctl is-enabled "$unit" 2>/dev/null || true)" "$(systemctl is-active "$unit" 2>/dev/null || true)" >> "$BACKUP/inventory/project-services.tsv"
done
systemctl cat klipper.service moonraker.service > "$BACKUP/inventory/existing-klipper-moonraker-units.txt" 2>/dev/null || true
ip -brief address > "$BACKUP/inventory/ip-address.txt" 2>/dev/null || true
ip route > "$BACKUP/inventory/ip-route.txt" 2>/dev/null || true

mkdir -p "$PREFIX"
rsync -a \
  --exclude '.git/' --exclude '.venv/' --exclude '.env' --exclude 'data/runs/' --exclude 'work/' \
  "$SOURCE/" "$PREFIX/"
chown -R "$SERVICE_USER":"$(id -gn "$SERVICE_USER")" "$PREFIX"
if ! su -s /bin/sh "$SERVICE_USER" -c "'$python_bin' -m venv '$PREFIX/.venv'"; then
  if "$python_bin" -c 'import virtualenv' >/dev/null 2>&1; then
    echo "stdlib venv is unavailable; using the detected virtualenv package"
    su -s /bin/sh "$SERVICE_USER" -c "'$python_bin' -m virtualenv --clear '$PREFIX/.venv'"
  else
    echo "Unable to create a virtual environment. Install python3-venv or virtualenv, then retry." >&2
    exit 1
  fi
fi
su -s /bin/sh "$SERVICE_USER" -c "'$PREFIX/.venv/bin/python' -m pip install --upgrade pip"
su -s /bin/sh "$SERVICE_USER" -c "'$PREFIX/.venv/bin/python' -m pip install '$PREFIX'"

cat > "$BACKUP/manifest.env" <<EOF
BACKUP_VERSION=1
BACKUP_ROLE=orangepi
BACKUP_CREATED_UTC=$timestamp
PREFIX=$PREFIX
SERVICE_USER=$SERVICE_USER
SOURCE=$SOURCE
EOF
echo "Installed application without changing Klipper or Moonraker. Backup: $BACKUP"
echo "Next: sudo deployment/orangepi/configure_services.sh --prefix $PREFIX --user $SERVICE_USER --backup $BACKUP --apply"
