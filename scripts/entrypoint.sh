#!/bin/sh
set -e

mkdir -p /app/data /app/data/backups /app/staticfiles

python manage.py migrate --noinput
python manage.py collectstatic --noinput

if [ "${IMPORT_CATALOG_ON_START:-0}" = "1" ] && [ -f "/app/categorias-productos.md" ]; then
  python manage.py importar_catalogo /app/categorias-productos.md
fi

if [ -n "${DJANGO_SUPERUSER_USERNAME:-}" ] && [ -n "${DJANGO_SUPERUSER_PASSWORD:-}" ]; then
  python manage.py ensure_superuser
fi

exec "$@"
