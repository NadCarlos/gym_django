from decimal import Decimal

from django.db.models import Sum

from administracion.models import Paciente, PacienteArea
from rehabilitacion.models import AsistenciaRehab, AsistenciaRehabTeorica


def resumen_asistencias_pacientes(fecha_desde, fecha_hasta):
    """Sumar por separado para evitar multiplicar horas al unir ambas asistencias."""
    campo_paciente = "id_agenda_rehab__id_paciente_area__id_paciente_id"

    def horas_por_paciente(modelo):
        return dict(
            modelo.objects.filter(
                fecha__range=(fecha_desde, fecha_hasta),
                id_agenda_rehab__id_paciente_area__id_area_id=2,
                id_agenda_rehab__id_profesional_area__id_area_id=2,
            ).order_by().values(campo_paciente).annotate(
                horas=Sum("id_agenda_rehab__tiempo"),
            ).values_list(campo_paciente, "horas")
        )

    teoricas = horas_por_paciente(AsistenciaRehabTeorica)
    reales = horas_por_paciente(AsistenciaRehab)
    activos = PacienteArea.objects.filter(id_area_id=2, activo=True).values("id_paciente_id")
    pacientes = Paciente.objects.filter(
        pk__in=set(activos.values_list("id_paciente_id", flat=True)) | teoricas.keys() | reales.keys(),
    ).order_by("apellido", "nombre", "pk").values("id", "apellido", "nombre")
    filas = []
    for paciente in pacientes:
        horas_teoricas = teoricas.get(paciente["id"], Decimal(0))
        horas_reales = reales.get(paciente["id"], Decimal(0))
        porcentaje = horas_reales * 100 / horas_teoricas if horas_teoricas else None
        color = "secondary"
        if porcentaje is not None:
            color = "success" if porcentaje >= 80 else "warning" if porcentaje >= 50 else "danger"
        filas.append(dict(paciente, horas_teoricas=horas_teoricas, horas_reales=horas_reales,
                          porcentaje=porcentaje, color=color))
    return filas
