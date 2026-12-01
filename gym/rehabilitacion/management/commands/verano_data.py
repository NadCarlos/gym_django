import json
import os

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from rehabilitacion.services.verano_copy import build_snapshot, import_snapshot


class Command(BaseCommand):
    help = "Exporta una copia selectiva desde CERMED o la importa una única vez en Verano vacío"

    def add_arguments(self, parser):
        parser.add_argument("action", choices=("export", "import"))
        parser.add_argument(
            "file", help="Ruta privada fuera de git; el export no sobrescribe archivos"
        )

    def handle(self, *args, **options):
        try:
            if options["action"] == "export":
                if settings.CERMED_INSTANCE == "verano":
                    raise CommandError(
                        "La exportación inicial debe ejecutarse desde CERMED principal"
                    )
                if connection.vendor == "mysql":
                    with connection.cursor() as cursor:
                        cursor.execute(
                            "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ"
                        )
                with transaction.atomic():
                    snapshot = build_snapshot()
                descriptor = os.open(
                    options["file"], os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600
                )
                with os.fdopen(descriptor, "w") as output:
                    json.dump(snapshot, output, ensure_ascii=False)
                self.stdout.write(
                    self.style.SUCCESS(
                        f"Copia selectiva: {len(snapshot['records'])} registros"
                    )
                )
            else:
                with open(options["file"]) as source:
                    counts = import_snapshot(json.load(source))
                for label, count in sorted(counts.items()):
                    self.stdout.write(f"{label}: {count}")
                self.stdout.write(
                    self.style.SUCCESS(
                        "Importación completada; informes y asistencias no se copiaron"
                    )
                )
        except (OSError, ValueError) as exc:
            raise CommandError(str(exc)) from exc
