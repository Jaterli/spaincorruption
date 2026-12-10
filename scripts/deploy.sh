#!/usr/bin/env bash
# Actualiza el código desplegado en el droplet. Uso: ~/spaincorruption/scripts/deploy.sh
set -euo pipefail
cd "$(dirname "$0")/.."

before=$(git rev-parse HEAD)
git pull --ff-only --quiet
after=$(git rev-parse HEAD)

# Solo reconstruye si cambió algo más que la documentación
if [ "$before" != "$after" ] && git diff --name-only "$before" "$after" | grep -qvE '\.md$'; then
  docker compose up -d --build
  # El reverse proxy resuelve spaincorruption_web al arrancar y el contenedor recreado puede tener otra IP
  docker exec nginx_reverse_proxy nginx -s reload 2>/dev/null || echo "Aviso: no se pudo recargar nginx_reverse_proxy"
  docker image prune -f
else
  echo "Sin cambios que desplegar."
fi
