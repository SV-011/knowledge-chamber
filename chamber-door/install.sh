#!/bin/bash
# Install the Sandbox Door from this repository (Offload Leg 7).
#
# The install path, carried in the repo:
#   1. Materialize the chamber root from the filed chain export
#      (chamber-state/assemble.py verifies every segment hash, the
#      whole-file hash, and the replay MATCH before writing).
#   2. Install the socket-activated systemd units with paths
#      pointing at THIS checkout (no coordinator workspace paths).
#   3. Enable the socket. The service is born by the act that
#      needs it and dismisses itself when the acts stop.
#
# Run as root (or with sudo) on the install host:
#   bash chamber-door/install.sh [REPO_DIR]
# REPO_DIR defaults to the parent directory of this script.
set -e
REPO_DIR="${1:-$(cd "$(dirname "$0")/.." && pwd)}"
ROOT="$REPO_DIR/chamber-state/root"

python3 "$REPO_DIR/chamber-state/assemble.py" --out "$ROOT"

sed "s|@REPO_DIR@|$REPO_DIR|g" \
  "$REPO_DIR/chamber-door/sandbox-door.socket" \
  > /etc/systemd/system/sandbox-door.socket
sed "s|@REPO_DIR@|$REPO_DIR|g" \
  "$REPO_DIR/chamber-door/sandbox-door.service" \
  > /etc/systemd/system/sandbox-door.service
systemctl daemon-reload
systemctl enable --now sandbox-door.socket
echo "sandbox-door socket: $(systemctl is-active sandbox-door.socket)"
echo "chamber root: $ROOT"
