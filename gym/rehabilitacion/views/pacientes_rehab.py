from calendar import monthrange
from collections import defaultdict

from django.views import View
from django.utils.decorators import method_decorator
from django.contrib.auth.decorators import login_required
from django.db import OperationalError
from django.shortcuts import render, redirect, HttpResponse
from django.db.models import Exists, OuterRef, Subquery
from utils.decorators import requiere_areas

import json
import pandas as pd
import io
from datetime import datetime, date

from administracion.filters import PacienteFilter
from rehabilitacion.filters import PacienteRehabFilter
from django.contrib import messages
from django.http import Http404, JsonResponse

from administracion.forms import (
    PacienteCreateForm,
    PacienteUpdateForm,
    )

from rehabilitacion.forms import PacienteRehabilitacionSituacionForm, HistorialAsistenciasRehabForm


from administracion.repositories.paciente import PacienteRepository
from administracion.repositories.obra_social import ObraSocialRepository
from administracion.repositories.sexo import SexoRepository
from administracion.repositories.prestacion import PrestacionRepository
from administracion.repositories.localidad import LocalidadRepository
from administracion.repositories.estado_civil import EstadoCivilRepository
from administracion.repositories.prestacion_paciente import PrestacionPacienteRepository
#from administracion.repositories.agenda import AgendaRepository
from administracion.repositories.prestacion_paciente import PrestacionPacienteRepository
from administracion.repositories.paciente_plan import PacientePlanRepository
from administracion.repositories.cuota import CuotaRepository
from administracion.repositories.paciente_area import PacienteAreaRepository
from administracion.repositories.area import AreaRepository
from rehabilitacion.repositories.rehabilitacion import PacienteRehabilitacionRepository
from rehabilitacion.repositories.alta import AltaRepository
from rehabilitacion.repositories.alta_etiologico import AltaEtiologicoRepository
from rehabilitacion.repositories.alta_funcional import AltaFuncionalRepository
from rehabilitacion.repositories.alta_tipo_discapacidad import AltaTipoDiscapacidadRepository

from rehabilitacion.repositories.estado_certificado import EstadoCertificadoRepository
from rehabilitacion.repositories.derivador import DerivadorRepository
from rehabilitacion.repositories.agenda_rehab import AgendaRehabRepository
from rehabilitacion.repositories.asistencia import AsistenciaRehabRepository
from rehabilitacion.repositories.situacion import PacienteRehabilitacionSituacionRepository
from rehabilitacion.services.ficha_ingreso_pdf import render_ficha_ingreso_pdf
from rehabilitacion.services.resumen_asistencias import resumen_asistencias_pacientes


estadoCertificadoRepo = EstadoCertificadoRepository()
derivadorRepo = DerivadorRepository()
pacienteRepo = PacienteRepository()
obraSocialRepo = ObraSocialRepository()
sexoRepo = SexoRepository()
prestacionRepo = PrestacionRepository()
localidadRepo = LocalidadRepository()
estadoCivilRepo = EstadoCivilRepository()
prestacionPacienteRepo = PrestacionPacienteRepository()
#agendaRepo = AgendaRepository()
pacientePlanRepo = PacientePlanRepository()
cuotaRepo = CuotaRepository()
pacienteAreaRepo = PacienteAreaRepository()
areaRepo = AreaRepository()
pacienteRehabRepo = PacienteRehabilitacionRepository()
altaRepo = AltaRepository()
altaEtiologicoRepo = AltaEtiologicoRepository()
altaFuncionalRepo = AltaFuncionalRepository()
altaTipoDiscapacidadRepo = AltaTipoDiscapacidadRepository()
agendaRepo = AgendaRehabRepository()
asistenciaRehabRepo = AsistenciaRehabRepository()
pacienteSituacionRepo = PacienteRehabilitacionSituacionRepository()


def nombres_relacionados(relaciones, attr_name):
    nombres = []
    for relacion in relaciones:
        objeto_relacionado = getattr(relacion, attr_name, None)
        if objeto_relacionado is not None:
            nombres.append(objeto_relacionado.nombre)
    return ", ".join(nombres)


def situacion_to_dict(situacion):
    if situacion is None:
        return None

    fecha_local = datetime.strptime(situacion.fecha, "%Y-%m-%d").date()
    return {
        "id": situacion.id,
        "idsituacion": situacion.idsituacion_id,
        "situacion": situacion.idsituacion.nombre,
        "fecha": fecha_local.isoformat(),
        "fecha_display": fecha_local.strftime("%d/%m/%Y"),
        "observaciones": situacion.observaciones or "",
    }


@method_decorator(login_required(login_url='login'), name='dispatch')
@method_decorator(requiere_areas("Rehabilitacion"), name="dispatch")
class PacientesRehabBulkAdd(View):
    def get(self, request):
        return render(
            request,
            'pacientes_rehab/bulk_add.html',
        )
    
    def post(self, request):
        try:
            file = request.FILES['file']
        except Exception:
            return redirect('error')
        excel = pd.read_excel(file)

        # [0]=id???,[1]=apellido,[2]=nombre,[3]=documento,[4]=direccion,[5]=telefono,[6]=celular,[7]=localidad,[8]=f.nac,[9]=idOSoc,[10]=eCiv,[11]=ideCiv,[12]=sex
        for data in excel.values:
            documento = data[3]
            
            paciente = pacienteRepo.filter_by_dni(numero_dni=documento, id_area=2)
            id_obra_social = data[9]
            id_estado_civil = data[11]

            try:
                obra_social = obraSocialRepo.get_by_name(nombre=id_obra_social)
            except:
                obra_social = None
            
            try:
                estado_civil = estadoCivilRepo.get_by_name(nombre=id_estado_civil)
            except:
                estado_civil = None

            pacienteRepo.update_o_soc_e_civ(
                paciente=paciente,
                obra_social=obra_social,
                estado_civil=estado_civil,
            )

        return redirect('inicio_rehab')


@method_decorator(login_required(login_url='login'), name='dispatch')
@method_decorator(requiere_areas("Rehabilitacion"), name="dispatch")
class PacientesActivosSwap(View):
    def get(self, request):
        pacientesGym = pacienteRepo.filter_pacientes_area_para_swap(state=True, id_area=1)

        for pacienteG in pacientesGym:
            pacienteAreaGym = pacienteAreaRepo.filter_by_id_area_and_paciente(id_area=1, id_paciente=pacienteG.id)
            pacienteAreaRepo.delete_by_activo(paciente_area=pacienteAreaGym)
            pacienteRepo.reactivate(paciente=pacienteG)

        return redirect('inicio_rehab')


@method_decorator(login_required(login_url='login'), name='dispatch')
@method_decorator(requiere_areas("Rehabilitacion", "Profesional"), name="dispatch")
class PacientesRehabList(View):
    template_name = 'pacientes_rehab/list.html'
    context_object_name = 'pacientes_rehab'
    allowed_orderings = {
        "apellido",
        "-apellido",
        "nombre",
        "-nombre",
        "numero_dni",
        "-numero_dni",
        "id_obra_social",
        "-id_obra_social",
        "id_sexo",
        "-id_sexo",
        "ultima_situacion",
        "-ultima_situacion",
    }

    def get_ordering(self, request):
        ordering = request.GET.get('ordering', 'apellido')
        if ordering not in self.allowed_orderings:
            return 'apellido'
        return ordering

    def get(self, request, state):
        queryset = pacienteRepo.filter_pacientes_area_with_ultima_situacion(state, id_area=2)

        es_profesional = request.user.groups.filter(name="Profesional").exists()
        filter_data = request.GET
        if es_profesional:
            filter_data = {
                field: request.GET.get(field, "").strip()
                for field in ("apellido", "numero_dni")
            }
            if not any(filter_data.values()):
                queryset = queryset.none()

        filterset = PacienteRehabFilter(filter_data, queryset)
        if es_profesional:
            for field in list(filterset.form.fields):
                if field not in ("apellido", "numero_dni"):
                    del filterset.form.fields[field]

        ordering = self.get_ordering(request)

        pacientes = filterset.qs.order_by(ordering)

        return render(
            request,
            self.template_name,
            dict(
                pacientes_count = None if es_profesional else pacientes.count(),
                es_profesional = es_profesional,
                pacientes = pacientes,
                form = filterset.form,
                ordering = ordering,
                state = state,
            )
        )
    

@method_decorator(login_required(login_url='login'), name='dispatch')
@method_decorator(requiere_areas("Rehabilitacion", "Profesional"), name="dispatch")
class ResumenAsistenciasPacientesRehab(View):
    http_method_names = ["get"]

    def get(self, request):
        hoy = date.today()
        form = HistorialAsistenciasRehabForm(data={
            "fecha_desde": request.GET.get("fecha_desde", hoy.replace(day=1).isoformat()),
            "fecha_hasta": request.GET.get(
                "fecha_hasta", hoy.replace(day=monthrange(hoy.year, hoy.month)[1]).isoformat(),
            ),
        })
        columnas = (
            ("paciente", "Paciente"),
            ("horas_teoricas", "Horas teóricas"),
            ("horas_reales", "Horas reales"),
            ("porcentaje", "Asistencia"),
        )
        ordering = request.GET.get("ordering", "paciente")
        campo = ordering.removeprefix("-")
        if campo not in {clave for clave, _ in columnas}:
            ordering, campo = "paciente", "paciente"
        descendente = ordering.startswith("-")
        pacientes = resumen_asistencias_pacientes(**form.cleaned_data) if form.is_valid() else []
        if campo == "paciente":
            pacientes.sort(
                key=lambda paciente: (paciente["apellido"].casefold(), paciente["nombre"].casefold(), paciente["id"]),
                reverse=descendente,
            )
        else:
            # Los porcentajes sin base teórica siempre quedan al final.
            con_valor = [paciente for paciente in pacientes if paciente[campo] is not None]
            sin_valor = [paciente for paciente in pacientes if paciente[campo] is None]
            pacientes = sorted(con_valor, key=lambda paciente: paciente[campo], reverse=descendente) + sin_valor
        if request.GET.get("export") == "xlsx" and form.is_valid():
            return self.exportar_excel(pacientes, **form.cleaned_data)
        parametros_exportacion = request.GET.copy()
        for clave, valor in form.data.items():
            parametros_exportacion[clave] = valor
        parametros_exportacion["ordering"] = ordering
        parametros_exportacion["export"] = "xlsx"
        encabezados = []
        for clave, etiqueta in columnas:
            parametros = request.GET.copy()
            for nombre, valor in form.data.items():
                parametros[nombre] = valor
            parametros.pop("export", None)
            parametros["ordering"] = f"-{clave}" if ordering == clave else clave
            encabezados.append({
                "etiqueta": etiqueta,
                "url": "?" + parametros.urlencode(),
                "numerico": clave != "paciente",
                "direccion": ("descending" if descendente else "ascending") if campo == clave else "none",
            })
        return render(request, "pacientes_rehab/resumen_asistencias.html", {
            "form": form, "pacientes": pacientes, "ordering": ordering, "encabezados": encabezados,
            "export_url": "?" + parametros_exportacion.urlencode(),
        })

    def exportar_excel(self, pacientes, fecha_desde, fecha_hasta):
        output = io.BytesIO()
        with pd.ExcelWriter(
            output, engine="xlsxwriter",
            engine_kwargs={"options": {"strings_to_formulas": False, "strings_to_urls": False}},
        ) as writer:
            workbook = writer.book
            sheet = workbook.add_worksheet("Asistencias")
            encabezado = workbook.add_format({"bold": True, "bg_color": "#009F95", "font_color": "white"})
            horas = workbook.add_format({"num_format": "0.00"})
            porcentaje = workbook.add_format({"num_format": "0.0%"})
            sheet.write(0, 0, f"Período: {fecha_desde:%d/%m/%Y} al {fecha_hasta:%d/%m/%Y}")
            sheet.write_row(2, 0, ["Paciente", "Horas teóricas", "Horas reales", "Asistencia"], encabezado)
            for fila, paciente in enumerate(pacientes, start=3):
                sheet.write_string(fila, 0, f"{paciente['apellido']}, {paciente['nombre']}")
                sheet.write_number(fila, 1, float(paciente["horas_teoricas"]), horas)
                sheet.write_number(fila, 2, float(paciente["horas_reales"]), horas)
                if paciente["porcentaje"] is None:
                    sheet.write_string(fila, 3, "Sin horas teóricas")
                else:
                    sheet.write_number(fila, 3, float(paciente["porcentaje"] / 100), porcentaje)
            sheet.set_column(0, 0, 38)
            sheet.set_column(1, 3, 22)
            sheet.freeze_panes(3, 1)
            sheet.autofilter(2, 0, len(pacientes) + 2, 3)
        response = HttpResponse(
            output.getvalue(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        response["Content-Disposition"] = (
            f'attachment; filename="resumen_asistencias_{fecha_desde}_{fecha_hasta}.xlsx"'
        )
        return response


@method_decorator(login_required(login_url='login'), name='dispatch')
@method_decorator(requiere_areas("Rehabilitacion", "Profesional"), name="dispatch")
class AsistenciasPacientesRehabList(View):
    template_name = 'pacientes_rehab/asistencias_list.html'
    context_object_name = 'pacientes_rehab'

    def get(self, request):
        fecha_str = request.GET.get("fecha")
        if fecha_str:
            fecha = datetime.strptime(fecha_str, "%Y-%m-%d").date()
        else:
            fecha = date.today()
        id_dia = fecha.weekday() + 1

        agenda = agendaRepo.filter_by_dia_asist_list(id_dia=id_dia, id_area=2)

        asistencia_cargada = (
            asistenciaRehabRepo.asistencias_cargadas_list(
                fecha=fecha,
                id_dia=id_dia
            )
        )

        primera_hora = agendaRepo.first_hora_inicio_by_paciente(id_dia=id_dia, id_area=2)

        pacientes_con_agenda = (
            pacienteRepo
            .filter_pacientes_area(state=True, id_area=2)
            .filter(id__in=agenda)
            .annotate(
                hora_inicio=Subquery(primera_hora),
                asistencia_cargada=Exists(asistencia_cargada)
            )
        )

        filterset = PacienteFilter(request.GET, queryset=pacientes_con_agenda)

        # Obtener el parámetro de ordenamiento
        ordering = request.GET.get('ordering', 'hora_inicio')

        # Obtener el queryset filtrado
        pacientes = filterset.qs

        # Si existe un campo de ordenamiento, aplicarlo
        if ordering:
            pacientes = filterset.qs.order_by(ordering)

        pacientes = list(pacientes)
        pacientes_count = len(pacientes)
        agenda_por_paciente = defaultdict(list)

        if pacientes:
            agendas_del_dia = (
                agendaRepo
                .filter_agenda_del_dia_by_pacientes(
                    id_dia=id_dia,
                    id_area=2,
                    pacientes_ids=[paciente.id for paciente in pacientes],
                )
                .annotate(
                    asistencia_cargada=Exists(
                        asistenciaRehabRepo.filter_by_agenda_date(
                            id_agenda_rehab=OuterRef("pk"),
                            fecha=fecha,
                        )
                    )
                )
            )

            for agenda_dia in agendas_del_dia:
                paciente_id = agenda_dia.id_paciente_area.id_paciente_id
                agenda_por_paciente[paciente_id].append(agenda_dia)

        for paciente in pacientes:
            paciente.agenda_del_dia = agenda_por_paciente[paciente.id]
            turnos_count = len(paciente.agenda_del_dia)
            asistencias_cargadas_count = sum(
                1 for turno in paciente.agenda_del_dia
                if turno.asistencia_cargada
            )
            paciente.asistencia_parcial = (
                0 < asistencias_cargadas_count < turnos_count
            )
            paciente.asistencia_completa = (
                turnos_count > 0
                and asistencias_cargadas_count == turnos_count
            )

        return render(
            request,
            self.template_name,
            dict(
                pacientes_count = pacientes_count,
                pacientes=pacientes,
                form=filterset.form,
                ordering=ordering,
                fecha=fecha,
                fecha_url=fecha.strftime("%Y-%m-%d"),
            )
        )


@method_decorator(login_required(login_url='login'), name='dispatch')
@method_decorator(requiere_areas("Rehabilitacion", "Profesional"), name="dispatch")
class AsistenciasPacientesRehabListToCSV(View):

    def get(self, request):
        fecha_str = request.GET.get("fecha")
        if fecha_str:
            fecha = datetime.strptime(fecha_str, "%Y-%m-%d").date()
        else:
            fecha = date.today()

        response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        response['Content-Disposition'] = f'attachment; filename=lista_asistencias_{fecha}.xlsx'
        id_dia = fecha.weekday() + 1

        agenda = agendaRepo.filter_by_dia_asist_list(id_dia=id_dia, id_area=2)

        asistencia_cargada = (
            asistenciaRehabRepo.asistencias_cargadas_list(
                fecha=fecha,
                id_dia=id_dia
            )
        )

        primera_hora = agendaRepo.first_hora_inicio_by_paciente(id_dia=id_dia, id_area=2)

        pacientes_con_agenda = (
            pacienteRepo
            .filter_pacientes_area(state=True, id_area=2)
            .filter(id__in=agenda)
            .annotate(
                hora_inicio=Subquery(primera_hora),
                asistencia_cargada=Exists(asistencia_cargada)
            )
        )

        filterset = PacienteFilter(request.GET, queryset=pacientes_con_agenda)
        pacientes = filterset.qs
        ordering = request.GET.get('ordering', 'hora_inicio')
        allowed_ordering = {
            'apellido', '-apellido',
            'nombre', '-nombre',
            'numero_dni', '-numero_dni',
            'hora_inicio', '-hora_inicio',
        }
        if ordering in allowed_ordering:
            pacientes = pacientes.order_by(ordering)

        data_lista = []
        for paciente in pacientes:

            data_lista.append([
                paciente.nombre,
                paciente.apellido,
                paciente.numero_dni,
                paciente.hora_inicio,
                "Cargada" if paciente.asistencia_cargada == True else "Pendiente",
                ])

        df = pd.DataFrame(data_lista, columns=[
            'Nombre',
            'Apellido',
            'Dni',
            'Hora',
            'Asistencia',
            ])

        # Use an in-memory output stream to avoid file system I/O
        output = io.BytesIO()

        with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
            df.to_excel(writer, sheet_name='Asistencias', index=False)

        response.write(output.getvalue())

        return response




@method_decorator(login_required(login_url='login'), name='dispatch')
@method_decorator(requiere_areas("Rehabilitacion", "Profesional"), name="dispatch")
class PacienteRehabDetail(View):

    def calcular_edad(self, fecha_nacimiento):
        hoy = date.today()
        return hoy.year - fecha_nacimiento.year - (
            (hoy.month, hoy.day) < (fecha_nacimiento.month, fecha_nacimiento.day)
        )

    def get(self, request, id):
        paciente = pacienteRepo.get_by_id(id=id)
        paciente.edad = self.calcular_edad(paciente.fecha_nacimiento)
        pacienteArea = pacienteAreaRepo.filter_by_id_area_and_paciente(id_area=2, id_paciente=paciente.id)
        rehabilitacion_paciente = pacienteRehabRepo.get_by_paciente_id_item(id_paciente=id)
        altas = []
        tiene_pendientes=False
        altas_funcionales = []
        ultima_situacion = None
        historial_situaciones = []
        situacion_form = None
        situaciones = []
        if rehabilitacion_paciente != None:
            ultima_situacion = pacienteSituacionRepo.get_ultima(
                id_paciente_rehabilitacion=rehabilitacion_paciente.id,
            )
            historial_situaciones = pacienteSituacionRepo.get_historial(
                id_paciente_rehabilitacion=rehabilitacion_paciente.id,
            )
            situacion_form = PacienteRehabilitacionSituacionForm(initial={
                "fecha": date.today(),
            })
            situaciones = situacion_form.fields["idsituacion"].queryset
            altas = list(altaRepo.filter_for_patient_detail(
                id_paciente_rehab=rehabilitacion_paciente.id,
            ))
            tiene_pendientes = any(not alta.dado_alta for alta in altas)
            for alta in altas:
                if not alta.dado_alta:
                    altas_funcionales.extend(alta.altas_funcionales)
        return render(
            request,
            'pacientes_rehab/detail.html',
            dict(
                paciente=paciente,
                pacienteArea=pacienteArea,
                rehabilitacion_paciente=rehabilitacion_paciente,
                altas=altas,
                tiene_pendientes=tiene_pendientes,
                altas_funcionales=altas_funcionales,
                ultima_situacion=ultima_situacion,
                historial_situaciones=historial_situaciones,
                situacion_form=situacion_form,
                situaciones=situaciones,
            )
        )


@method_decorator(login_required(login_url='login'), name='dispatch')
@method_decorator(requiere_areas("Rehabilitacion", "Profesional"), name="dispatch")
class PacienteRehabHistorialAsistencias(View):
    http_method_names = ["get"]

    def get(self, request, id):
        paciente = pacienteRepo.get_by_id(id=id)
        if paciente is None:
            raise Http404("Paciente no encontrado")
        hoy = date.today()
        asistencias_form = HistorialAsistenciasRehabForm(data={
            "fecha_desde": request.GET.get("fecha_desde", hoy.isoformat()),
            "fecha_hasta": request.GET.get("fecha_hasta", hoy.isoformat()),
        })
        asistencias = []
        if asistencias_form.is_valid():
            asistencias = asistenciaRehabRepo.historial_paciente(
                id_paciente=paciente.id,
                **asistencias_form.cleaned_data,
            )
        return render(request, "pacientes_rehab/historial_asistencias.html", {
            "paciente": paciente,
            "asistencias": asistencias,
            "asistencias_form": asistencias_form,
        })


@method_decorator(login_required(login_url='login'), name='dispatch')
@method_decorator(requiere_areas("Rehabilitacion", "Profesional"), name="dispatch")
class PacienteRehabFichaPDF(View):
    http_method_names = ["get"]

    def get(self, request, id):
        paciente = pacienteRepo.get_by_id(id=id)
        rehabilitacion_paciente = pacienteRehabRepo.get_by_paciente_id_item(
            id_paciente=id,
        )
        pdf = render_ficha_ingreso_pdf(
            paciente=paciente,
            rehabilitacion=rehabilitacion_paciente,
            generated_on=date.today(),
        )
        filename = f"ficha_ingreso_{paciente.apellido}_{paciente.nombre}.pdf"
        response = HttpResponse(pdf, content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response


@method_decorator(login_required(login_url='login'), name='dispatch')
@method_decorator(requiere_areas("Rehabilitacion", "Profesional"), name="dispatch")
class PacienteRehabUltimaSituacion(View):
    http_method_names = ["get"]

    def get(self, request, id):
        rehabilitacion_paciente = pacienteRehabRepo.get_by_paciente_id_item(id_paciente=id)
        if rehabilitacion_paciente is None:
            return JsonResponse({"situacion": None}, status=404)

        ultima_situacion = pacienteSituacionRepo.get_ultima(
            id_paciente_rehabilitacion=rehabilitacion_paciente.id,
        )
        return JsonResponse({"situacion": situacion_to_dict(ultima_situacion)})


@method_decorator(login_required(login_url='login'), name='dispatch')
@method_decorator(requiere_areas("Rehabilitacion", "Profesional"), name="dispatch")
class PacienteRehabHistorialSituaciones(View):
    http_method_names = ["get"]

    def get(self, request, id):
        rehabilitacion_paciente = pacienteRehabRepo.get_by_paciente_id_item(id_paciente=id)
        if rehabilitacion_paciente is None:
            return JsonResponse({"situaciones": []}, status=404)

        historial = pacienteSituacionRepo.get_historial(
            id_paciente_rehabilitacion=rehabilitacion_paciente.id,
        )
        return JsonResponse({
            "situaciones": [situacion_to_dict(situacion) for situacion in historial],
        })


@method_decorator(login_required(login_url='login'), name='dispatch')
@method_decorator(requiere_areas("Rehabilitacion"), name="dispatch")
class PacienteRehabSituacionCreate(View):
    http_method_names = ["post"]

    def post(self, request, id):
        paciente = pacienteRepo.get_by_id(id=id)
        if paciente is None:
            return redirect("error")

        rehabilitacion_paciente = pacienteRehabRepo.get_by_paciente_id_item(id_paciente=id)
        if rehabilitacion_paciente is None:
            messages.error(request, "El paciente no tiene datos de rehabilitación cargados.")
            return redirect("paciente_rehab_detail", paciente.id)

        form = PacienteRehabilitacionSituacionForm(request.POST)
        if form.is_valid():
            pacienteSituacionRepo.create(
                idpacienterehabilitacion=rehabilitacion_paciente,
                idsituacion=form.cleaned_data["idsituacion"],
                fecha=form.cleaned_data["fecha"],
                observaciones=form.cleaned_data["observaciones"],
            )
            messages.success(request, "Estado del paciente actualizado.")
            return redirect("paciente_rehab_detail", paciente.id)

        messages.error(request, "No se pudo registrar el estado. Revise los datos ingresados.")
        return redirect("paciente_rehab_detail", paciente.id)


@method_decorator(login_required(login_url='login'), name='dispatch')
@method_decorator(requiere_areas("Rehabilitacion"), name="dispatch")
class PacienteRehabSituacionUpdate(View):
    http_method_names = ["post"]

    def post(self, request, id, situacion_id):
        paciente = pacienteRepo.get_by_id(id=id)
        if paciente is None:
            return redirect("error")

        rehabilitacion_paciente = pacienteRehabRepo.get_by_paciente_id_item(id_paciente=id)
        if rehabilitacion_paciente is None:
            messages.error(request, "El paciente no tiene datos de rehabilitación cargados.")
            return redirect("paciente_rehab_detail", paciente.id)

        paciente_situacion = pacienteSituacionRepo.get_by_id_for_paciente(
            id=situacion_id,
            id_paciente_rehabilitacion=rehabilitacion_paciente.id,
        )
        if paciente_situacion is None:
            messages.error(request, "No se encontró el estado indicado.")
            return redirect("paciente_rehab_detail", paciente.id)

        form = PacienteRehabilitacionSituacionForm(request.POST, instance=paciente_situacion)
        if form.is_valid():
            pacienteSituacionRepo.update(
                paciente_situacion=paciente_situacion,
                idsituacion=form.cleaned_data["idsituacion"],
                fecha=form.cleaned_data["fecha"],
                observaciones=form.cleaned_data["observaciones"],
            )
            messages.success(request, "Estado del paciente actualizado.")
            return redirect("paciente_rehab_detail", paciente.id)

        messages.error(request, "No se pudo editar el estado. Revise los datos ingresados.")
        return redirect("paciente_rehab_detail", paciente.id)


@method_decorator(login_required(login_url='login'), name='dispatch')
@method_decorator(requiere_areas("Rehabilitacion"), name="dispatch")
class PacienteRehabSituacionDelete(View):
    http_method_names = ["post"]

    def post(self, request, id, situacion_id):
        paciente = pacienteRepo.get_by_id(id=id)
        if paciente is None:
            return redirect("error")

        rehabilitacion_paciente = pacienteRehabRepo.get_by_paciente_id_item(id_paciente=id)
        if rehabilitacion_paciente is None:
            messages.error(request, "El paciente no tiene datos de rehabilitación cargados.")
            return redirect("paciente_rehab_detail", paciente.id)

        paciente_situacion = pacienteSituacionRepo.get_by_id_for_paciente(
            id=situacion_id,
            id_paciente_rehabilitacion=rehabilitacion_paciente.id,
        )
        if paciente_situacion is None:
            messages.error(request, "No se encontró el estado indicado.")
            return redirect("paciente_rehab_detail", paciente.id)

        pacienteSituacionRepo.delete(paciente_situacion=paciente_situacion)
        messages.success(request, "Estado del paciente eliminado.")
        return redirect("paciente_rehab_detail", paciente.id)
    

@method_decorator(login_required(login_url='login'), name='dispatch')
@method_decorator(requiere_areas("Rehabilitacion"), name="dispatch")
class PacienteRehabCreate(View):

    def get(self, request):
        pacientes_dni_gym = pacienteRepo.dni_list_segun_area(id_area=1)
        pacientes_dni_fisio = pacienteRepo.dni_list_segun_area(id_area=3)
        pacientes_dni_area_actual = pacienteRepo.dni_list_segun_area(id_area=2)
        obra_social = obraSocialRepo.get_by_name(nombre="Particular")
        sexo = sexoRepo.get_by_name(nombre="Masculino")
        estado_civil = estadoCivilRepo.get_by_name(nombre="Soltero")
        localidad = localidadRepo.get_by_name(nombre="Rio Cuarto")
        form = PacienteCreateForm(initial = {
            'id_usuario': request.user,
            'id_obra_social': obra_social.id,
            'id_sexo': sexo.id,
            'id_estado_civil': estado_civil.id,
            'id_localidad': localidad.id,
            }
        )
        return render(
            request,
            'pacientes_rehab/create.html',
            dict(
                form=form,
                pacientes_dni_gym=json.dumps(pacientes_dni_gym),
                pacientes_dni_fisio=json.dumps(pacientes_dni_fisio),
                pacientes_dni_area_actual=json.dumps(pacientes_dni_area_actual),
            )
        )

    def post(self, request):
        form = PacienteCreateForm(request.POST)
        if not form.is_valid():
            pacientes_dni_gym = pacienteRepo.dni_list_segun_area(id_area=1)
            pacientes_dni_fisio = pacienteRepo.dni_list_segun_area(id_area=3)
            pacientes_dni_area_actual = pacienteRepo.dni_list_segun_area(id_area=2)
            return render(
                request,
                'pacientes_rehab/create.html',
                dict(
                    form=form,
                    pacientes_dni_gym=json.dumps(pacientes_dni_gym),
                    pacientes_dni_fisio=json.dumps(pacientes_dni_fisio),
                    pacientes_dni_area_actual=json.dumps(pacientes_dni_area_actual),
                )
            )

        area = areaRepo.get_by_id(id=2)
        paciente, area_created = pacienteRepo.create_in_area(
            id_area=area,
            id_usuario=request.user,
            nombre=form.cleaned_data['nombre'].upper(),
            apellido=form.cleaned_data['apellido'].upper(),
            numero_dni=form.cleaned_data['numero_dni'],
            fecha_nacimiento=form.cleaned_data['fecha_nacimiento'],
            id_obra_social=form.cleaned_data['id_obra_social'],
            id_estado_civil=form.cleaned_data['id_estado_civil'],
            id_sexo=form.cleaned_data['id_sexo'],
            id_localidad=form.cleaned_data['id_localidad'],
            direccion=form.cleaned_data['direccion'],
            telefono=form.cleaned_data['telefono'],
            celular=form.cleaned_data['celular'],
            email=form.cleaned_data['email'],
            observaciones=form.cleaned_data['observaciones'],
        )
        if not area_created:
            return redirect('error_paciente_existente')
        return redirect('paciente_rehab_detail', paciente.id)
        

@method_decorator(login_required(login_url='login'), name='dispatch')
@method_decorator(requiere_areas("Rehabilitacion"), name="dispatch")
class PacienteRehabUpdate(View):

    def get(self, request, id):
        paciente = pacienteRepo.get_by_id(id=id)
        form = PacienteUpdateForm(instance=paciente)
        return render(
            request,
            'pacientes_rehab/update.html',
            dict(
                form=form,
                paciente=paciente,
            )
        )

    def post(self, request, id):
        form = PacienteUpdateForm(request.POST)
        paciente = pacienteRepo.get_by_id(id=id)
        try:
            if form.is_valid():
                dni = form.cleaned_data['numero_dni']
                dni=int(dni)
                pacienteExistente = pacienteRepo.filter_by_dni(numero_dni=dni, id_area=1)
                if pacienteExistente is None or pacienteExistente.id == paciente.id:
                    nombre = form.cleaned_data['nombre']
                    nombre = nombre.upper()
                    apellido = form.cleaned_data['apellido']
                    apellido = apellido.upper()
                    pacienteRepo.update(
                        paciente=paciente,
                        nombre=nombre,
                        apellido=apellido,
                        numero_dni=form.cleaned_data['numero_dni'],
                        direccion=form.cleaned_data['direccion'],
                        telefono=form.cleaned_data['telefono'],
                        celular=form.cleaned_data['celular'],
                        email=form.cleaned_data['email'],
                        observaciones=form.cleaned_data['observaciones'],
                        fecha_nacimiento=form.cleaned_data['fecha_nacimiento'],
                        obra_social=form.cleaned_data['id_obra_social'],
                        estado_civil=form.cleaned_data['id_estado_civil'],
                        sexo=form.cleaned_data['id_sexo'],
                        localidad=form.cleaned_data['id_localidad'],
                        )
                    return redirect('paciente_rehab_detail', paciente.id)
                else:
                    return redirect('error_paciente_existente')
        except OperationalError:
            raise
        except Exception:
            return redirect('error')
        return render(
            request,
            'pacientes_rehab/update.html',
            dict(
                form=form,
                paciente=paciente,
            )
        )
        

@method_decorator(login_required(login_url='login'), name='dispatch')
@method_decorator(requiere_areas("Gimnasio", "Rehabilitacion"), name="dispatch")
class PacienteRehabDelete(View):
    http_method_names = ["post"]

    def post(self, request, id, *args, **kwargs):
        paciente = pacienteRepo.get_by_id(id=id)
        if paciente is None:
            return redirect('error')
        today = date.today()
        pacienteArea = pacienteAreaRepo.filter_by_id_area_and_paciente(id_area=2, id_paciente=paciente.id)
        if pacienteArea is None:
            return redirect('error')
        agendaRepo.deactivate_for_patient_area(
            id_paciente_area=pacienteArea.id,
            fecha_fin=today,
        )

        paciente_plan = pacientePlanRepo.filter_by_paciente_activo(id_paciente=id)
        if paciente_plan != None:
            pacientePlanRepo.delete_by_activo(paciente_plan=paciente_plan)


        # Altas
        rehabilitacion_paciente = pacienteRehabRepo.get_by_paciente_id_item(id_paciente=id)
        if rehabilitacion_paciente:
            alta = altaRepo.filter_by_paciente_rehab_id_activa(id_paciente_rehab=rehabilitacion_paciente.id)
            if alta:
                altas_tipo_discapacidad = altaTipoDiscapacidadRepo.filter_all_by_alta_id(alta_id=alta.id)
                altas_etiologicos = altaEtiologicoRepo.filter_all_by_alta_id(alta_id=alta.id)
                altas_funcionales = altaFuncionalRepo.filter_all_by_alta_id(alta_id=alta.id)

                fecha_alta = today
                dado_alta = True
                altas_funcionales = altaFuncionalRepo.filter_by_alta_id(alta_id=alta.id)
                altas_tipo_discapacidad = altaTipoDiscapacidadRepo.filter_by_alta_id(alta_id=alta.id)
                altas_etiologicos = altaEtiologicoRepo.filter_by_alta_id(alta_id=alta.id)

                if altas_funcionales:
                    for alta_funcional in altas_funcionales:
                        altaFuncionalRepo.delete_by_activo(alta_funcional=alta_funcional)
                if altas_tipo_discapacidad:
                    for alta_tipo_discapacidad in altas_tipo_discapacidad:
                        altaTipoDiscapacidadRepo.delete_by_activo(alta_tipo_discapacidad=alta_tipo_discapacidad)
                if altas_etiologicos:
                    for alta_etiologico in altas_etiologicos:
                        altaEtiologicoRepo.delete_by_activo(alta_etiologico=alta_etiologico)

                altaRepo.terminate(
                    alta=alta,
                    fecha_alta=fecha_alta,
                    dado_alta=dado_alta,
                )

        pacienteArea = pacienteAreaRepo.filter_by_id_area_and_paciente(id_area=2, id_paciente=paciente.id)
        pacienteAreaRepo.delete_by_activo(paciente_area=pacienteArea)
        return redirect('pacientes_rehab_list', True)
        

@method_decorator(login_required(login_url='login'), name='dispatch')
@method_decorator(requiere_areas("Rehabilitacion"), name="dispatch")
class PacienteRehabCreateFromExistent(View):
    http_method_names = ["post"]

    def post(self, request):
        dni = request.POST.get('dni')
        dni = int(dni)
        paciente = pacienteRepo.get_by_dni(numero_dni=dni)
        if paciente is None:
            return redirect('error')
        user = request.user
        area = areaRepo.get_by_id(id=2)
        
        paciente_area = pacienteAreaRepo.create(
            id_paciente=paciente,
            id_area=area,
            id_usuario=user,
        )

        return redirect('paciente_rehab_detail', paciente.id)


@method_decorator(login_required(login_url='login'), name='dispatch')
@method_decorator(requiere_areas("Rehabilitacion", "Profesional"), name="dispatch")
class PacienteRehabToCsv(View):

    def get(self, request, id):
        response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        response['Content-Disposition'] = 'attachment; filename=paciente_detail.xlsx'

        paciente = pacienteRepo.get_by_id(id=id)
        rehabilitacion_paciente = pacienteRehabRepo.get_by_paciente_id_item(id_paciente=id)
        ultima_situacion = None
        if rehabilitacion_paciente is not None:
            ultima_situacion = pacienteSituacionRepo.get_ultima(
                id_paciente_rehabilitacion=rehabilitacion_paciente.id,
            )

        data_paciente = []
        data_paciente.append([
            paciente.nombre,
            paciente.apellido,
            paciente.numero_dni,
            paciente.direccion,
            paciente.telefono,
            paciente.celular,
            paciente.fecha_nacimiento,
            paciente.observaciones,
            paciente.activo,
            paciente.id_obra_social.nombre if paciente.id_obra_social else '',
            paciente.id_estado_civil.nombre if paciente.id_estado_civil else '',
            paciente.id_localidad.nombre if paciente.id_localidad else '',
            paciente.id_sexo.nombre if paciente.id_sexo else '',
            ])

        df = pd.DataFrame(data_paciente, columns=[
            'Nombre',
            'Apellido',
            'Dni',
            'Direccion',
            'Telefono',
            'Celular',
            'Fecha de nacimiento',
            'observaciones',
            'activo',
            'obra social',
            'estado civil',
            'localidad',
            'sexo',
            ])
        
        data_paciente_rehabilitacion = []
        if rehabilitacion_paciente is not None:
            data_paciente_rehabilitacion.append([
                rehabilitacion_paciente.nombre_tutor,
                rehabilitacion_paciente.celular_tutor,
                rehabilitacion_paciente.hijos,
                rehabilitacion_paciente.id_estado_certificado.nombre if rehabilitacion_paciente.id_estado_certificado else '',
                rehabilitacion_paciente.vencimiento_certificado,
                rehabilitacion_paciente.fecha_junta,
                rehabilitacion_paciente.vencimiento_presupuesto,
                rehabilitacion_paciente.id_derivador.nombre if rehabilitacion_paciente.id_derivador else '',
                rehabilitacion_paciente.id_conocer.nombre if rehabilitacion_paciente.id_conocer else '',
                rehabilitacion_paciente.id_obra_social.nombre if rehabilitacion_paciente.id_obra_social else '',
                rehabilitacion_paciente.numero_afiliado,
                rehabilitacion_paciente.puerto_esperanza,
                ultima_situacion.idsituacion.nombre if ultima_situacion else '',
            ])
        
        df_rehab = pd.DataFrame(data_paciente_rehabilitacion, columns=[
            'Nombre Tutor',
            'Celular',
            'Hijos',
            'Estado Certificado',
            'Vencimiento Certificado',
            'Fecha Junta',
            'Vto Presupuesto',
            'Derivador',
            'Conocio por',
            'obra social',
            'numero afiliado',
            'Puerto Esperanza',
            'Ultima Situacion',
            ])

        # Use an in-memory output stream to avoid file system I/O
        output = io.BytesIO()

        with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
            df.to_excel(writer, sheet_name='Paciente', index=False)
            df_rehab.to_excel(writer, sheet_name='Datos Rehabilitacion', index=False)

        response.write(output.getvalue())

        return response
    

@method_decorator(login_required(login_url='login'), name='dispatch')
@method_decorator(requiere_areas("Rehabilitacion", "Profesional"), name="dispatch")
class PacienteAltasToCsv(View):

    def get(self, request, id):
        response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        response['Content-Disposition'] = 'attachment; filename=altas_paciente.xlsx'

        paciente = pacienteRepo.get_by_id(id=id)
        rehabilitacion_paciente = pacienteRehabRepo.get_by_paciente_id_item(id_paciente=id)
        altas = list(altaRepo.filter_for_patient_detail(
            id_paciente_rehab=rehabilitacion_paciente.id,
        ))

        data = []
        for alta in altas:
            data.append([
                alta.fecha,
                nombres_relacionados(
                    alta.altas_etiologicos,
                    "id_diagnostico_etiologico",
                ),
                nombres_relacionados(
                    alta.altas_tipo_discapacidad,
                    "id_tipo_discapacidad",
                ),
                nombres_relacionados(
                    alta.altas_funcionales,
                    "id_diagnostico_funcional",
                ),
                alta.dado_alta,
                alta.fecha_alta,
                ])

        df = pd.DataFrame(data, columns=[
            'Fecha',
            'Diagnosticos Etiologicos',
            'Tipos Discapacidad',
            'Diagnosticos Funcionales',
            'Dado Alta',
            'Fecha Alta',
            ])

        alta_activa = next(
            (alta for alta in altas if not alta.dado_alta),
            None,
        )
        data_tipos_discapacidad = []
        data_diagnosticos_etiologicos = []
        data_diagnosticos_funcionales = []
        if alta_activa is not None:
            altas_tipo_discapacidad = alta_activa.altas_tipo_discapacidad
            for alta_tipo_discapacidad in altas_tipo_discapacidad:
                data_tipos_discapacidad.append([
                    alta_tipo_discapacidad.id_tipo_discapacidad.nombre,
                    alta_tipo_discapacidad.observaciones,
                ])

            altas_etiologicos = alta_activa.altas_etiologicos
            for alta_etiologico in altas_etiologicos:
                data_diagnosticos_etiologicos.append([
                    alta_etiologico.id_diagnostico_etiologico.nombre,
                    alta_etiologico.observaciones,
                ])

            altas_funcionales = alta_activa.altas_funcionales
            for alta_funcional in altas_funcionales:
                data_diagnosticos_funcionales.append([
                    alta_funcional.id_diagnostico_funcional.nombre,
                    alta_funcional.observaciones,
                ])

        df_tipos_discapacidad = pd.DataFrame(
            data_tipos_discapacidad,
            columns=[
                'Tipo Discapacidad',
                'Observaciones',
            ],
        )

        df_diagnosticos_etiologicos = pd.DataFrame(
            data_diagnosticos_etiologicos,
            columns=[
                'Diagnostico Etiologico',
                'Observaciones',
            ],
        )

        df_diagnosticos_funcionales = pd.DataFrame(
            data_diagnosticos_funcionales,
            columns=[
                'Diagnostico Funcional',
                'Observaciones',
            ],
        )
        
        # Use an in-memory output stream to avoid file system I/O
        output = io.BytesIO()

        with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
            df.to_excel(writer, sheet_name='Altas', index=False)
            df_tipos_discapacidad.to_excel(
                writer,
                sheet_name='Tipos discapacidad',
                index=False,
            )
            df_diagnosticos_etiologicos.to_excel(
                writer,
                sheet_name='Diag etiologicos',
                index=False,
            )
            df_diagnosticos_funcionales.to_excel(
                writer,
                sheet_name='Diagnosticos funcionales',
                index=False,
            )

        response.write(output.getvalue())

        return response
    

@method_decorator(login_required(login_url='login'), name='dispatch')
@method_decorator(requiere_areas("Rehabilitacion"), name="dispatch")
class PacienteRehabRedirectFromExistent(View):

    def redirect_from_dni(self, dni):
        dni = int(dni)
        paciente = pacienteRepo.get_by_dni(numero_dni=dni)
        if paciente is None:
            return redirect('error')

        return redirect('paciente_rehab_detail', paciente.id)

    def get(self, request):
        return self.redirect_from_dni(request.GET.get('dni'))

    def post(self, request):
        return self.redirect_from_dni(request.POST.get('dni'))
