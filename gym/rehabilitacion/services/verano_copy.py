"""One-time, selective snapshot; never copies reports, attendance or finance."""

import json
from collections import Counter, defaultdict
from datetime import datetime, time

from django.apps import apps
from django.conf import settings
from django.contrib.auth.models import Group, Permission, User
from django.contrib.contenttypes.models import ContentType
from django.core import serializers
from django.core.serializers.json import DjangoJSONEncoder
from django.core.management.base import CommandError
from django.db import connection, transaction

from gym.instance import VERANO_GROUPS


CATALOGS = {
    "administracion.pais",
    "administracion.provincia",
    "administracion.localidad",
    "administracion.obrasocial",
    "administracion.estadocivil",
    "administracion.sexo",
    "administracion.prestacion",
    "administracion.tratamiento",
    "administracion.dia",
    "rehabilitacion.estadocertificado",
    "rehabilitacion.derivador",
    "rehabilitacion.conocer",
    "rehabilitacion.situacion",
    "rehabilitacion.tipodiscapacidad",
    "rehabilitacion.diagnosticoetiologico",
    "rehabilitacion.diagnosticofuncional",
    "rehabilitacion.tipoinforme",
}
COPY_MODELS = CATALOGS | {
    "administracion.area",
    "administracion.paciente",
    "administracion.pacientearea",
    "administracion.profesional",
    "administracion.profesionalarea",
    "administracion.profesionaltratamiento",
    "rehabilitacion.pacienterehabilitacion",
    "rehabilitacion.pacienterehabilitacionsituacion",
    "rehabilitacion.alta",
    "rehabilitacion.altatipodiscapacidad",
    "rehabilitacion.altaetiologico",
    "rehabilitacion.altafuncional",
    "rehabilitacion.agendarehab",
    "rehabilitacion.disponibilidadprofesionalrehab",
    "auth.user",
    "auth.group",
}


class SnapshotEncoder(DjangoJSONEncoder):
    def default(self, value):
        # Django's default JSON encoder truncates timestamps to milliseconds.
        if isinstance(value, (datetime, time)):
            return value.isoformat()
        return super().default(value)


def build_snapshot():
    selected = defaultdict(set)

    def add(label, **filters):
        selected[label].update(
            apps.get_model(label).objects.filter(**filters).values_list("pk", flat=True)
        )

    for label in CATALOGS:
        add(label)
    add("administracion.area", pk=2)
    if not selected["administracion.area"]:
        raise CommandError("No existe el área de rehabilitación (id=2) en origen")
    add("administracion.pacientearea", id_area_id=2)
    add("administracion.profesionalarea", id_area_id=2)
    patient_areas = selected["administracion.pacientearea"]
    professional_areas = selected["administracion.profesionalarea"]
    professional_ids = (
        apps.get_model("administracion.ProfesionalArea")
        .objects.filter(
            pk__in=professional_areas,
        )
        .values_list("id_profesional_id", flat=True)
    )
    add("administracion.profesionaltratamiento", id_profesional_id__in=professional_ids)
    add("rehabilitacion.pacienterehabilitacion", id_paciente_area_id__in=patient_areas)
    rehab_ids = selected["rehabilitacion.pacienterehabilitacion"]
    add(
        "rehabilitacion.pacienterehabilitacionsituacion",
        idpacienterehabilitacion_id__in=rehab_ids,
    )
    add("rehabilitacion.alta", id_paciente_rehabilitacion_id__in=rehab_ids)
    for label in ("altatipodiscapacidad", "altaetiologico", "altafuncional"):
        add(f"rehabilitacion.{label}", id_alta_id__in=selected["rehabilitacion.alta"])
    add(
        "rehabilitacion.agendarehab",
        id_paciente_area_id__in=patient_areas,
        id_profesional_area_id__in=professional_areas,
    )
    add(
        "rehabilitacion.disponibilidadprofesionalrehab",
        id_profesional_area_id__in=professional_areas,
    )

    enabled_users = set(
        User.objects.filter(
            groups__name__in=VERANO_GROUPS,
        ).values_list("pk", flat=True)
    )
    enabled_users.update(
        User.objects.filter(is_staff=True).values_list("pk", flat=True)
    )
    enabled_users.update(
        User.objects.filter(is_superuser=True).values_list("pk", flat=True)
    )
    selected["auth.user"].update(enabled_users)

    # Include forward dependencies only, never unrelated reverse relations.
    while True:
        before = sum(map(len, selected.values()))
        for label, ids in list(selected.items()):
            model = apps.get_model(label)
            for field in model._meta.concrete_fields:
                if not field.is_relation:
                    continue
                target = field.related_model._meta.label_lower
                if target not in COPY_MODELS:
                    raise CommandError(f"Dependencia no prevista: {label}.{field.name}")
                values = model.objects.filter(pk__in=ids).values_list(
                    field.attname, flat=True
                )
                selected[target].update(value for value in values if value is not None)
        if before == sum(map(len, selected.values())):
            break

    # Group permissions use natural keys, because Permission IDs differ between databases.
    group_ids = User.groups.through.objects.filter(
        user_id__in=enabled_users
    ).values_list("group_id", flat=True)
    selected["auth.group"].update(group_ids)
    selected["auth.group"].update(
        Group.objects.filter(name__in=VERANO_GROUPS).values_list("pk", flat=True)
    )
    order = ["auth.group", "auth.user"] + sorted(
        COPY_MODELS - {"auth.group", "auth.user"}
    )
    objects = []
    for label in order:
        for obj in (
            apps.get_model(label).objects.filter(pk__in=selected[label]).order_by("pk")
        ):
            if label == "auth.user" and obj.pk not in enabled_users:
                # Preserve authorship without granting access to former/out-of-scope users.
                obj.is_active = False
                obj.is_staff = False
                obj.is_superuser = False
                obj.set_unusable_password()
            objects.append(obj)
    records = json.loads(
        serializers.serialize(
            "json", objects, use_natural_foreign_keys=True, cls=SnapshotEncoder
        )
    )
    for record in records:
        if record["model"] == "auth.user" and record["pk"] not in enabled_users:
            record["fields"]["groups"] = []
            record["fields"]["user_permissions"] = []
    return {
        "format": "cermed-verano-v1",
        "source_database": connection.settings_dict["NAME"],
        "records": records,
    }


def import_snapshot(snapshot):
    if (
        settings.CERMED_INSTANCE != "verano"
        or connection.settings_dict["NAME"] != "cermed_verano"
    ):
        raise CommandError(
            "La importación solo puede ejecutarse en la base cermed_verano de Verano"
        )
    if connection.vendor == "mysql":
        with connection.cursor() as cursor:
            cursor.execute("SELECT GET_LOCK('cermed_verano_initial_import', 0)")
            if cursor.fetchone()[0] != 1:
                raise CommandError("Ya hay otra importación de Verano en ejecución")
        try:
            return _import_snapshot(snapshot)
        finally:
            with connection.cursor() as cursor:
                cursor.execute("SELECT RELEASE_LOCK('cermed_verano_initial_import')")
    return _import_snapshot(snapshot)


def _restore_permission_references(records):
    """Old snapshots can reference stale content types or custom permissions.

    Preserve these authorization keys as metadata, without restoring removed
    models. Their original display names are not present in v1 snapshots.
    """
    references = set()
    for record in records:
        field = {
            "auth.group": "permissions",
            "auth.user": "user_permissions",
        }.get(record["model"])
        if field:
            for key in record["fields"].get(field, []):
                if (
                    not isinstance(key, (list, tuple))
                    or len(key) != 3
                    or not all(isinstance(part, str) and part for part in key)
                ):
                    raise CommandError(
                        "La copia contiene una referencia de permiso no válida"
                    )
                references.add(tuple(key))
    for codename, app_label, model in sorted(references):
        content_type, _ = ContentType.objects.get_or_create(
            app_label=app_label,
            model=model,
        )
        Permission.objects.get_or_create(
            content_type=content_type,
            codename=codename,
            defaults={"name": codename},
        )


def _import_snapshot(snapshot):
    if snapshot.get("format") != "cermed-verano-v1" or not isinstance(
        snapshot.get("records"), list
    ):
        raise CommandError("Formato de copia no válido")
    if snapshot.get("source_database") == "cermed_verano":
        raise CommandError("El origen no puede ser la propia base de Verano")
    records = snapshot["records"]
    seen = set()
    for record in records:
        label, pk = record.get("model"), record.get("pk")
        if (
            label not in COPY_MODELS
            or not isinstance(pk, int)
            or pk <= 0
            or (label, pk) in seen
        ):
            raise CommandError(
                "La copia contiene modelos o identificadores no permitidos"
            )
        if label in {"administracion.pacientearea", "administracion.profesionalarea"}:
            if record["fields"].get("id_area") != 2:
                raise CommandError("La copia contiene registros de otra área")
        if label == "administracion.area" and pk != 2:
            raise CommandError("La copia contiene otra área")
        seen.add((label, pk))
    if ("administracion.area", 2) not in seen:
        raise CommandError("La copia no contiene el área de rehabilitación")

    # Refuse a repeat import or any initialized target; never merge or overwrite.
    for app_label in (
        "administracion",
        "rehabilitacion",
        "finanzas",
        "entrada",
        "usuarios",
        "home",
        "auth",
    ):
        for model in apps.get_app_config(app_label).get_models():
            if model._meta.label_lower in {
                "auth.permission",
                "rehabilitacion.situacion",
            }:
                continue
            if model.objects.exists():
                raise CommandError(
                    f"Destino no vacío: {model._meta.label_lower}. No se importó nada"
                )
    situation = apps.get_model("rehabilitacion.Situacion")
    if situation.objects.exclude(pk=1, nombre="Carga inicial").exists():
        raise CommandError("Destino con situaciones propias; no se importó nada")

    with connection.constraint_checks_disabled():
        with transaction.atomic():
            # The sole migration seed can be replaced after checking emptiness.
            situation.objects.all().delete()
            _restore_permission_references(records)
            deferred = []
            for obj in serializers.deserialize(
                "json", json.dumps(records), handle_forward_references=True
            ):
                obj.save()
                if obj.deferred_fields:
                    deferred.append(obj)
            for obj in deferred:
                obj.save_deferred_fields()
            connection.check_constraints()
    return Counter(record["model"] for record in records)
