#!/bin/zsh
set -eu
cd "$(dirname "$0")"
if [[ ! -x .venv/bin/python ]]; then
  echo "Falta el entorno local. Consulta la instalación en README.md."
  exit 1
fi
echo "ParkAgent se abrirá en el navegador. Deja esta ventana abierta mientras lo usas."
echo "Pulsa Control+C para detener la aplicación."
exec .venv/bin/python -m services.review serve --port 8767 --open --refresh
