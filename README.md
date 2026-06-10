# SCSP Inventario

Aplicacion Django liviana para controlar stock de papeleria en red local. No maneja caja, ventas ni ingresos.

## Uso con Docker

1. Ajusta `.env`, especialmente `DJANGO_SUPERUSER_PASSWORD`.
2. Ejecuta:

```bash
docker compose up -d --build
```

3. Abre `http://localhost:8000` en la PC principal o `http://IP-DE-LA-PC:8000` desde otro equipo de la red.
4. Entra con el usuario configurado en `.env`.

El primer arranque ejecuta migraciones, importa `categorias-productos.md` y crea el superusuario.

## Comandos utiles

```bash
docker compose logs -f
docker compose exec web python manage.py importar_catalogo categorias-productos.md
docker compose exec web python manage.py backup_db
docker compose exec web python manage.py createsuperuser
```

## Desarrollo local sin Docker

```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python manage.py migrate
.venv/bin/python manage.py importar_catalogo categorias-productos.md
.venv/bin/python manage.py createsuperuser
.venv/bin/python manage.py runserver 0.0.0.0:8000
```

## Restaurar respaldo SQLite

1. Deten el contenedor: `docker compose down`.
2. Copia el respaldo elegido sobre `data/db.sqlite3` dentro del volumen o restaura desde Docker Desktop.
3. Levanta la app: `docker compose up -d`.

En Windows, los respaldos quedan visibles en la carpeta `backups` del proyecto cuando se usa `docker-compose.yml`.
