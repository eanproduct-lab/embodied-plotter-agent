#!/usr/bin/env sh
set -eu

usage() {
  echo "Usage: $0 [--output DIR]"
}

OUTPUT=""
while [ "$#" -gt 0 ]; do
  case "$1" in
    --output) OUTPUT=${2:?missing output directory}; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown argument: $1" >&2; usage >&2; exit 2 ;;
  esac
done

timestamp=$(date -u +%Y%m%dT%H%M%SZ)
if [ -z "$OUTPUT" ]; then
  if [ "$(id -u)" -eq 0 ]; then
    OUTPUT="/var/backups/embodied-plotter-agent/atol-$timestamp"
  else
    OUTPUT="$HOME/embodied-plotter-backups/atol-$timestamp"
  fi
fi

case "$OUTPUT" in
  /|"$HOME"|/home|/etc|/var) echo "Refusing unsafe backup target: $OUTPUT" >&2; exit 1 ;;
esac
if [ -e "$OUTPUT" ]; then
  echo "Refusing to overwrite existing backup: $OUTPUT" >&2
  exit 1
fi

umask 077
mkdir -p "$OUTPUT/files" "$OUTPUT/inventory"

home_dir=$HOME
config_link="$home_dir/printer_data/config"
config_dir=""
if [ -e "$config_link" ]; then
  config_dir=$(readlink -f "$config_link")
  cp -a "$config_dir" "$OUTPUT/files/printer-config"
fi

ks_config=""
for candidate in \
  "$config_link/KlipperScreen.conf" \
  "$home_dir/.config/KlipperScreen/KlipperScreen.conf" \
  "$home_dir/KlipperScreen.conf"; do
  if [ -f "$candidate" ]; then ks_config=$candidate; break; fi
done
if [ -n "$ks_config" ]; then cp -a "$ks_config" "$OUTPUT/files/KlipperScreen.conf"; fi

: > "$OUTPUT/inventory/services.tsv"
for unit in KlipperScreen.service klipper.service moonraker.service crowsnest.service nginx.service; do
  fragment=$(systemctl show -p FragmentPath --value "$unit" 2>/dev/null || true)
  enabled=$(systemctl is-enabled "$unit" 2>/dev/null || true)
  active=$(systemctl is-active "$unit" 2>/dev/null || true)
  printf '%s\t%s\t%s\t%s\n' "$unit" "$fragment" "$enabled" "$active" >> "$OUTPUT/inventory/services.tsv"
  if [ -n "$fragment" ] && [ -f "$fragment" ]; then
    cp -a "$fragment" "$OUTPUT/files/$unit"
  fi
done

uname -a > "$OUTPUT/inventory/uname.txt"
cat /etc/os-release > "$OUTPUT/inventory/os-release.txt" 2>/dev/null || true
id > "$OUTPUT/inventory/id.txt"
ip -brief address > "$OUTPUT/inventory/ip-address.txt" 2>/dev/null || true
ip route > "$OUTPUT/inventory/ip-route.txt" 2>/dev/null || true
command -v apt apt-get dnf yum pacman zypper apk > "$OUTPUT/inventory/package-managers.txt" 2>/dev/null || true
systemctl list-unit-files --type=service > "$OUTPUT/inventory/unit-files.txt" 2>/dev/null || true

cat > "$OUTPUT/manifest.env" <<EOF
BACKUP_VERSION=1
BACKUP_ROLE=atol
BACKUP_CREATED_UTC=$timestamp
HOME_DIR=$home_dir
CONFIG_LINK=$config_link
CONFIG_DIR=$config_dir
KLIPPERSCREEN_CONFIG=$ks_config
EOF

if command -v sha256sum >/dev/null 2>&1; then
  find "$OUTPUT/files" "$OUTPUT/inventory" -type f -exec sha256sum {} \; > "$OUTPUT/SHA256SUMS"
fi

printf 'ATOL backup created: %s\n' "$OUTPUT"
printf 'Rollback: sudo deployment/atol/restore_atol.sh --backup %s --apply\n' "$OUTPUT"

