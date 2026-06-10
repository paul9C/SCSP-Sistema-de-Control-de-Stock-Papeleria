import os
import shutil
from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Crea un respaldo del archivo SQLite."

    def add_arguments(self, parser):
        parser.add_argument(
            "--destino",
            default=os.environ.get("SCSP_BACKUP_DIR", settings.DATA_DIR / "backups"),
            help="Carpeta donde guardar el respaldo.",
        )

    def handle(self, *args, **options):
        db_path = Path(settings.DATABASES["default"]["NAME"])
        if not db_path.exists():
            raise CommandError(f"No existe la base de datos: {db_path}")

        destino = Path(options["destino"])
        destino.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        backup_path = destino / f"scsp-db-{timestamp}.sqlite3"
        shutil.copy2(db_path, backup_path)
        self.stdout.write(self.style.SUCCESS(f"Respaldo creado: {backup_path}"))
