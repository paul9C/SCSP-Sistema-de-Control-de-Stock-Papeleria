# Plan SCSP: Inventario Django En Docker Para Red Local

## Tareas
- [x] Crear proyecto Django dockerizado.
- [x] Configurar Dockerfile, compose, variables `.env`, volumen de datos y arranque con Gunicorn.
- [x] Crear modelos, migraciones, admin y usuarios.
- [x] Crear importador del Markdown y probar que importe 15 categorías y 318 productos.
- [x] Crear CRUD simple de categorías y productos.
- [x] Crear entradas, salidas y ajustes de stock con historial.
- [x] Crear dashboard y filtros rápidos.
- [x] Crear vista de restock, impresión y PDF descargable.
- [x] Agregar estilos responsivos livianos.
- [x] Crear backups y documentación de restauración.
- [x] Crear guía Windows 10: Docker Desktop, WSL2, firewall, IP fija y tarea programada.
- [x] Ejecutar pruebas, build Docker y prueba manual en red local.
- [x] Marcar cada tarea como terminada en `PLAN-STOCK.md` al completarla.

## Validacion Ejecutada
- `python manage.py check`
- `python manage.py test` con 8 pruebas
- `python manage.py migrate --noinput`
- `python manage.py importar_catalogo categorias-productos.md` con 15 categorias y 318 productos
- `python manage.py backup_db`
- `python manage.py collectstatic --noinput`
- `docker compose build`
- `docker compose up -d`
- `docker compose exec -T web python manage.py test` con 8 pruebas
- `docker compose exec -T web python manage.py backup_db`
- `curl http://127.0.0.1:8000/login/`
- `curl http://192.168.100.19:8000/login/`
