#!/usr/bin/env sh
set -eu

usage() { echo "Usage: $0 --backup DIR [--apply]"; }
BACKUP=""
APPLY=false
while [ "$#" -gt 0 ]; do
  case "$1" in
    --backup) BACKUP=${2:?missing backup}; shift 2 ;;
    --apply) APPLY=true; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown argument: $1" >&2; exit 2 ;;
  esac
done
[ -n "$BACKUP" ] && [ -f "$BACKUP/manifest.env" ] || { usage >&2; exit 2; }

manifest_value() { sed -n "s/^$1=//p" "$BACKUP/manifest.env" | head -1; }
[ "$(manifest_value BACKUP_ROLE)" = "atol" ] || { echo "Not an ATOL backup" >&2; exit 1; }
config_dir=$(manifest_value CONFIG_DIR)
ks_config=$(manifest_value KLIPPERSCREEN_CONFIG)
case "$config_dir" in /mnt/*|/home/*) : ;; "") : ;; *) echo "Unsafe config restore path: $config_dir" >&2; exit 1 ;; esac
case "$ks_config" in /mnt/*|/home/*) : ;; "") : ;; *) echo "Unsafe KlipperScreen restore path: $ks_config" >&2; exit 1 ;; esac

echo "Backup: $BACKUP"
echo "Config target: ${config_dir:-not recorded}"
echo "KlipperScreen target: ${ks_config:-not recorded}"
echo "Service states will be restored from inventory/services.tsv"
if [ "$APPLY" != true ]; then echo "DRY RUN — pass --apply to restore"; exit 0; fi
[ "$(id -u)" -eq 0 ] || { echo "Restore apply requires root" >&2; exit 1; }

if [ -n "$config_dir" ] && [ -d "$BACKUP/files/printer-config" ]; then
  mkdir -p "$config_dir"
  cp -a "$BACKUP/files/printer-config/." "$config_dir/"
fi
if [ -n "$ks_config" ] && [ -f "$BACKUP/files/KlipperScreen.conf" ]; then
  mkdir -p "$(dirname "$ks_config")"
  cp -a "$BACKUP/files/KlipperScreen.conf" "$ks_config"
fi
for saved in "$BACKUP"/files/*.service; do
  [ -f "$saved" ] || continue
  unit=$(basename "$saved")
  fragment=$(awk -F '\t' -v unit="$unit" '$1==unit {print $2}' "$BACKUP/inventory/services.tsv")
  case "$fragment" in /etc/systemd/system/*) cp -a "$saved" "$fragment" ;; *) : ;; esac
done
systemctl daemon-reload
while IFS="$(printf '\t')" read -r unit _fragment enabled active; do
  [ -n "$unit" ] || continue
  case "$enabled" in enabled|enabled-runtime) systemctl enable "$unit" >/dev/null 2>&1 || true ;; disabled) systemctl disable "$unit" >/dev/null 2>&1 || true ;; esac
  case "$active" in active) systemctl restart "$unit" || true ;; inactive|failed) systemctl stop "$unit" || true ;; esac
done < "$BACKUP/inventory/services.tsv"
echo "ATOL restore completed. Backup was not deleted: $BACKUP"

