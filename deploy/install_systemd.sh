#!/usr/bin/env bash
set -euo pipefail

if [[ "${EUID}" -ne 0 ]]; then
  echo "Run as root: sudo bash deploy/install_systemd.sh"
  exit 1
fi

APP_USER="${APP_USER:-pi}"
APP_DIR="${APP_DIR:-/opt/basicstream}"
SERVICE_NAME="basicstream.service"
SERVICE_PATH="/etc/systemd/system/${SERVICE_NAME}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"

echo "[install] Installing BasicStream to ${APP_DIR}"
mkdir -p "${APP_DIR}"
cp -f "${REPO_DIR}/"*.py "${APP_DIR}/"
cp -f "${REPO_DIR}/requirements.txt" "${APP_DIR}/"
cp -f "${REPO_DIR}/config.example.json" "${APP_DIR}/"
mkdir -p "${APP_DIR}/web"
cp -f "${REPO_DIR}/web/index.html" "${APP_DIR}/web/"

if [[ ! -f "${APP_DIR}/config.json" ]]; then
  cp -f "${APP_DIR}/config.example.json" "${APP_DIR}/config.json"
  echo "[install] Created default config.json"
fi

echo "[install] Installing Python dependencies"
/usr/bin/python3 -m pip install -r "${APP_DIR}/requirements.txt"

echo "[install] Writing service file ${SERVICE_PATH}"
sed \
  -e "s|^User=.*|User=${APP_USER}|" \
  -e "s|^WorkingDirectory=.*|WorkingDirectory=${APP_DIR}|" \
  -e "s|^ExecStart=.*|ExecStart=/usr/bin/python3 ${APP_DIR}/start_stream.py --config ${APP_DIR}/config.json --web-port 8080|" \
  "${REPO_DIR}/deploy/basicstream.service" > "${SERVICE_PATH}"

chown -R "${APP_USER}:${APP_USER}" "${APP_DIR}"

echo "[install] Reloading systemd and enabling service"
systemctl daemon-reload
systemctl enable "${SERVICE_NAME}"
systemctl restart "${SERVICE_NAME}"

echo "[install] Done."
echo "[install] Check status: systemctl status ${SERVICE_NAME}"
echo "[install] Follow logs:   journalctl -u ${SERVICE_NAME} -f"
