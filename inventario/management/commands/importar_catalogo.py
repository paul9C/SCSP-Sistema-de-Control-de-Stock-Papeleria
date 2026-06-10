import re
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from inventario.models import Categoria, Producto


CATEGORY_RE = re.compile(r"^(\d+)\.\s+(.+)$")


def parse_catalogo(path):
    categoria = None
    subtitulo = None
    for raw_line in Path(path).read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line == "---":
            continue

        category_match = CATEGORY_RE.match(line)
        if category_match:
            categoria = {
                "orden": int(category_match.group(1)),
                "nombre": category_match.group(2).strip(),
            }
            subtitulo = None
            yield ("categoria", categoria)
            continue

        if categoria is None:
            continue

        if line.startswith("* "):
            nombre = line[2:].strip()
            if subtitulo:
                nombre = f"{subtitulo} - {nombre}"
            yield (
                "producto",
                {
                    "categoria": categoria["nombre"],
                    "nombre": nombre,
                },
            )
            continue

        subtitulo = line


class Command(BaseCommand):
    help = "Importa categorias y productos desde categorias-productos.md."

    def add_arguments(self, parser):
        parser.add_argument("archivo", nargs="?", default="categorias-productos.md")

    @transaction.atomic
    def handle(self, *args, **options):
        path = Path(options["archivo"])
        if not path.exists():
            raise CommandError(f"No existe el archivo: {path}")

        categorias = {}
        productos_creados = 0
        productos_existentes = 0
        categorias_creadas = 0

        for kind, data in parse_catalogo(path):
            if kind == "categoria":
                categoria, created = Categoria.objects.update_or_create(
                    nombre=data["nombre"],
                    defaults={"orden": data["orden"], "activa": True},
                )
                categorias[data["nombre"]] = categoria
                if created:
                    categorias_creadas += 1
            elif kind == "producto":
                categoria = categorias.get(data["categoria"])
                if categoria is None:
                    raise CommandError(f"Producto sin categoria: {data['nombre']}")
                _, created = Producto.objects.get_or_create(
                    categoria=categoria,
                    nombre=data["nombre"],
                    defaults={
                        "precio": 0,
                        "stock_actual": 0,
                        "stock_minimo": 0,
                        "activo": True,
                    },
                )
                if created:
                    productos_creados += 1
                else:
                    productos_existentes += 1

        total_categorias = Categoria.objects.count()
        total_productos = Producto.objects.count()
        self.stdout.write(
            self.style.SUCCESS(
                "Catalogo importado: "
                f"{len(categorias)} categorias leidas "
                f"({categorias_creadas} nuevas), "
                f"{productos_creados} productos nuevos, "
                f"{productos_existentes} existentes. "
                f"Totales: {total_categorias} categorias, {total_productos} productos."
            )
        )
