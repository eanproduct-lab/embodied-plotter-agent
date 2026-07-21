#!/usr/bin/env sh
set -eu

usage() { echo "Usage: $0 --lan-cidr CIDR --backup DIR [--camera-port 8080] [--apply]"; }
LAN=""
BACKUP=""
CAMERA_PORT=""
APPLY=false
while [ "$#" -gt 0 ]; do
  case "$1" in
    --lan-cidr) LAN=${2:?missing CIDR}; shift 2 ;;
    --backup) BACKUP=${2:?missing backup}; shift 2 ;;
    --camera-port) CAMERA_PORT=${2:?missing port}; shift 2 ;;
    --apply) APPLY=true; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown argument: $1" >&2; exit 2 ;;
  esac
done
[ -n "$LAN" ] && [ -n "$BACKUP" ] || { usage >&2; exit 2; }
case "$LAN" in *[!0-9a-fA-F.:/]*) echo "Invalid CIDR" >&2; exit 2 ;; esac
[ -f "$BACKUP/manifest.env" ] || { echo "Backup manifest missing" >&2; exit 1; }

backend=none
command -v ufw >/dev/null 2>&1 && backend=ufw
echo "Detected firewall backend: $backend"
echo "Proposed LAN-only TCP allows: 8000 (agent), 7125 (Moonraker)${CAMERA_PORT:+, $CAMERA_PORT (camera)}"
if [ "$APPLY" != true ]; then echo "DRY RUN — no firewall changes"; exit 0; fi
[ "$(id -u)" -eq 0 ] || { echo "--apply requires root" >&2; exit 1; }
[ "$backend" = ufw ] || { echo "Apply is implemented only for detected ufw; configure nftables/firewalld manually" >&2; exit 1; }
ufw status verbose > "$BACKUP/inventory/ufw-before.txt" 2>/dev/null || true
ufw allow from "$LAN" to any port 8000 proto tcp
ufw allow from "$LAN" to any port 7125 proto tcp
[ -n "$CAMERA_PORT" ] && ufw allow from "$LAN" to any port "$CAMERA_PORT" proto tcp
cat > "$BACKUP/firewall-rollback.sh" <<EOF
#!/usr/bin/env sh
set -eu
ufw delete allow from $LAN to any port 8000 proto tcp || true
ufw delete allow from $LAN to any port 7125 proto tcp || true
${CAMERA_PORT:+ufw delete allow from $LAN to any port $CAMERA_PORT proto tcp || true}
EOF
chmod 700 "$BACKUP/firewall-rollback.sh"
echo "Firewall rules added; ufw enable/disable state was not changed."

