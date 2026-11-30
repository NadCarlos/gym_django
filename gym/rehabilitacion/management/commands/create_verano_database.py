from copy import deepcopy

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import ConnectionHandler


class Command(BaseCommand):
    help = "Crea cermed_verano y su usuario exclusivo en el MySQL actual, sin modificar CERMED"

    def handle(self, *args, **options):
        import os

        password = os.environ.get("VERANO_MYSQL_PASSWORD", "")
        config = deepcopy(settings.DATABASES["default"])
        if (
            settings.CERMED_INSTANCE != "principal"
            or config["ENGINE"] != "django.db.backends.mysql"
        ):
            raise CommandError("Ejecutar desde CERMED principal conectado a MySQL")
        root_password = config.get("MYSQL_ROOT_PASSWORD")
        if not password or not root_password:
            raise CommandError(
                "Se requieren VERANO_MYSQL_PASSWORD y MYSQL_ROOT_PASSWORD"
            )
        config.update(USER="root", PASSWORD=root_password, NAME="mysql")
        root = ConnectionHandler({"default": config})["default"]
        try:
            with root.cursor() as cursor:
                cursor.execute(
                    "SELECT SCHEMA_NAME FROM INFORMATION_SCHEMA.SCHEMATA WHERE SCHEMA_NAME = %s",
                    ["cermed_verano"],
                )
                if cursor.fetchone():
                    raise CommandError("cermed_verano ya existe; no se modificó")
                cursor.execute(
                    "SELECT User FROM mysql.user WHERE User = %s", ["cermed_verano"]
                )
                if cursor.fetchone():
                    raise CommandError(
                        "El usuario cermed_verano ya existe; no se modificó"
                    )
                cursor.execute(
                    "CREATE DATABASE cermed_verano CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
                )
                cursor.execute(
                    "CREATE USER 'cermed_verano'@'%%' IDENTIFIED BY %s REQUIRE SSL",
                    [password],
                )
                cursor.execute(
                    "GRANT ALL PRIVILEGES ON cermed_verano.* TO 'cermed_verano'@'%'"
                )
            self.stdout.write(
                self.style.SUCCESS("Base y usuario exclusivos de Verano creados")
            )
        finally:
            root.close()
