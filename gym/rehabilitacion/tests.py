from datetime import date, time
import os
import threading
from time import monotonic
from unittest.mock import MagicMock, patch
from types import SimpleNamespace
from uuid import uuid4

from django.contrib.auth.models import Group, User
from django.db import OperationalError, connection
from django.http import HttpResponse
from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.template.loader import render_to_string
from django.utils import timezone

from administracion.models import (
    Area,
    Dia,
    EstadoCivil,
    Localidad,
    ObraSocial,
    Paciente,
    PacienteArea,
    Pais,
    Profesional,
    ProfesionalArea,
    Provincia,
    Sexo,
    Tratamiento,
)
from administracion.repositories.paciente import PacienteRepository
from administracion.views.agenda import AgendaDelete
from administracion.views.pacientes import PacienteDelete, PacienteRedirectFromExistent
from rehabilitacion.models import (
    Alta,
    AltaEtiologico,
    AltaFuncional,
    AltaTipoDiscapacidad,
    Conocer,
    Derivador,
    DiagnosticoEtiologico,
    DiagnosticoFuncional,
    EstadoCertificado,
    PacienteRehabilitacion,
    PacienteRehabilitacionSituacion,
    Situacion,
    TipoDiscapacidad,
    Turno,
    AgendaRehab,
    DisponibilidadProfesionalRehab,
)
from rehabilitacion.forms import AltaCreateForm, HistorialAsistenciasRehabForm
from rehabilitacion.repositories.disponibilidad_profesional_rehab import DisponibilidadProfesionalRehabRepository
from rehabilitacion.repositories.rehabilitacion import PacienteRehabilitacionRepository
from rehabilitacion.repositories.alta import AltaRepository
from rehabilitacion.repositories.situacion import PacienteRehabilitacionSituacionRepository
from rehabilitacion.repositories.turno import TurnoRepository
from rehabilitacion.views.agenda import (
    AgendaPacienteRehabUpdate,
    AgendaProfesionalRehab,
    AgendaProfesionalRehabToPDF,
    AgendaRehabDelete,
    DisponibilidadProfesionalRehabDelete,
)
from rehabilitacion.views.pacitentes_fisiatria import (
    PacienteFisiatriaDelete,
    PacienteFisiatriaRedirectFromExistent,
)
from rehabilitacion.views.pacientes_rehab import (
    AsistenciasPacientesRehabListToCSV,
    PacienteRehabDelete,
    PacienteRehabFichaPDF,
    PacienteRehabRedirectFromExistent,
    PacientesRehabList,
)
from rehabilitacion.views.turno import TurnoDelete
from rehabilitacion.services.ficha_ingreso_pdf import (
    build_ficha_fields,
    render_ficha_ingreso_pdf,
)


class HistorialAsistenciasRehabFormTests(SimpleTestCase):
    def test_accepts_same_day_and_multiple_day_ranges(self):
        for hasta in ("2026-11-01", "2026-11-25"):
            with self.subTest(hasta=hasta):
                form = HistorialAsistenciasRehabForm(data={
                    "fecha_desde": "2026-11-01", "fecha_hasta": hasta,
                })
                self.assertTrue(form.is_valid(), form.errors)
                self.assertEqual(form.cleaned_data["fecha_desde"], date(2026, 11, 1))

    def test_rejects_reversed_invalid_and_empty_dates(self):
        for desde, hasta in (
            ("2026-11-25", "2026-11-01"),
            ("2026-02-30", "2026-11-25"),
            ("", "2026-11-25"),
        ):
            with self.subTest(desde=desde, hasta=hasta):
                form = HistorialAsistenciasRehabForm(data={
                    "fecha_desde": desde, "fecha_hasta": hasta,
                })
                self.assertFalse(form.is_valid())


class AsistenciasPacientesRehabExportTests(SimpleTestCase):
    def test_export_link_preserves_active_filters(self):
        request = RequestFactory().get(
            "/rehabilitacion/pacientes/asistencias_list/",
            {
                "fecha": "2026-09-14",
                "apellido": "Perez",
                "numero_dni": "123",
                "ordering": "apellido",
            },
        )

        html = render_to_string(
            "pacientes_rehab/asistencias_list.html",
            {
                "pacientes": [],
                "pacientes_count": 0,
                "form": SimpleNamespace(apellido="", numero_dni=""),
                "fecha": date(2026, 9, 14),
            },
            request=request,
        )

        self.assertIn(
            "pacientes/asistencias_to_csv/?fecha=2026-09-14&amp;apellido=Perez"
            "&amp;numero_dni=123&amp;ordering=apellido",
            html,
        )

    def test_export_applies_date_patient_filters_and_ordering(self):
        request = RequestFactory().get(
            "/rehabilitacion/pacientes/asistencias_to_csv/",
            {
                "fecha": "2026-09-14",
                "apellido": "Perez",
                "numero_dni": "123",
                "ordering": "-apellido",
            },
        )
        paciente = SimpleNamespace(
            nombre="Ana",
            apellido="Perez",
            numero_dni="12345678",
            hora_inicio=time(9, 0),
            asistencia_cargada=True,
        )
        pacientes_con_agenda = MagicMock()
        pacientes_filtrados = MagicMock()
        pacientes_filtrados.order_by.return_value = [paciente]

        with (
            patch("rehabilitacion.views.pacientes_rehab.agendaRepo") as agenda_repo,
            patch("rehabilitacion.views.pacientes_rehab.asistenciaRehabRepo") as asistencia_repo,
            patch("rehabilitacion.views.pacientes_rehab.pacienteRepo") as paciente_repo,
            patch("rehabilitacion.views.pacientes_rehab.Subquery", return_value="hora"),
            patch("rehabilitacion.views.pacientes_rehab.Exists", return_value="asistencia"),
            patch("rehabilitacion.views.pacientes_rehab.PacienteFilter") as paciente_filter,
        ):
            paciente_repo.filter_pacientes_area.return_value.filter.return_value.annotate.return_value = pacientes_con_agenda
            paciente_filter.return_value.qs = pacientes_filtrados

            response = AsistenciasPacientesRehabListToCSV().get(request)

        agenda_repo.filter_by_dia_asist_list.assert_called_once_with(
            id_dia=1,
            id_area=2,
        )
        asistencia_repo.asistencias_cargadas_list.assert_called_once_with(
            fecha=date(2026, 9, 14),
            id_dia=1,
        )
        paciente_filter.assert_called_once_with(
            request.GET,
            queryset=pacientes_con_agenda,
        )
        pacientes_filtrados.order_by.assert_called_once_with("-apellido")
        self.assertEqual(
            response["Content-Disposition"],
            "attachment; filename=lista_asistencias_2026-09-14.xlsx",
        )


class FichaIngresoPDFTests(SimpleTestCase):
    def setUp(self):
        self.paciente = SimpleNamespace(
            nombre="Ana",
            apellido="Pérez",
            numero_dni="12345678",
            fecha_nacimiento=date(1990, 5, 20),
            telefono="0358 123456",
            celular="358 555555",
            direccion="Sobremonte 123",
            id_sexo=SimpleNamespace(nombre="Femenino"),
            id_estado_civil=SimpleNamespace(nombre="Soltero"),
            id_localidad=SimpleNamespace(nombre="Río Cuarto"),
            id_obra_social=SimpleNamespace(nombre="Obra Social General"),
        )
        self.rehabilitacion = SimpleNamespace(
            id_obra_social=SimpleNamespace(nombre="Obra Social Rehab"),
            numero_afiliado="A-456",
            id_estado_certificado=SimpleNamespace(nombre="SI"),
            vencimiento_certificado=date(2027, 6, 30),
            nombre_tutor="Juan Pérez",
            celular_tutor="358 444444",
            id_conocer=SimpleNamespace(nombre="Derivación profesional"),
        )

    def test_maps_existing_patient_and_rehabilitation_data(self):
        fields = build_ficha_fields(self.paciente, self.rehabilitacion)

        self.assertEqual(fields["nombre_completo"], "Pérez, Ana")
        self.assertEqual(fields["fecha_nacimiento"], "20/05/1990")
        self.assertEqual(fields["obra_social"], "Obra Social Rehab")
        self.assertEqual(fields["numero_afiliado"], "A-456")
        self.assertTrue(fields["certificado_si"])
        self.assertFalse(fields["certificado_no"])
        self.assertEqual(fields["vencimiento_certificado"], "30/06/2027")
        self.assertEqual(fields["nombre_responsable"], "Juan Pérez")

    def test_leaves_rehabilitation_fields_blank_when_data_does_not_exist(self):
        self.paciente.id_obra_social = None

        fields = build_ficha_fields(self.paciente, None)

        self.assertEqual(fields["obra_social"], "")
        self.assertEqual(fields["numero_afiliado"], "")
        self.assertEqual(fields["nombre_responsable"], "")
        self.assertEqual(fields["como_contacto"], "")
        self.assertFalse(fields["certificado_si"])
        self.assertFalse(fields["certificado_no"])

    def test_historical_placeholder_values_are_rendered_as_blank(self):
        self.rehabilitacion.nombre_tutor = "NO"
        self.rehabilitacion.numero_afiliado = "0"

        fields = build_ficha_fields(self.paciente, self.rehabilitacion)

        self.assertEqual(fields["nombre_responsable"], "")
        self.assertEqual(fields["numero_afiliado"], "")

    def test_generates_a_pdf_document(self):
        result = render_ficha_ingreso_pdf(
            self.paciente,
            self.rehabilitacion,
            generated_on=date(2026, 9, 21),
        )

        self.assertTrue(result.startswith(b"%PDF"))
        self.assertGreater(len(result), 1000)

    @patch("rehabilitacion.views.pacientes_rehab.pacienteRehabRepo")
    @patch("rehabilitacion.views.pacientes_rehab.pacienteRepo")
    def test_download_endpoint_returns_pdf_attachment(
        self,
        paciente_repo,
        rehabilitacion_repo,
    ):
        paciente_repo.get_by_id.return_value = self.paciente
        rehabilitacion_repo.get_by_paciente_id_item.return_value = self.rehabilitacion
        request = RequestFactory().get("/rehabilitacion/pacientes/1/ficha.pdf")
        request.user = SimpleNamespace(is_authenticated=True, is_superuser=True)

        response = PacienteRehabFichaPDF.as_view()(request, id=1)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertEqual(
            response["Content-Disposition"],
            'attachment; filename="ficha_ingreso_Pérez_Ana.pdf"',
        )
        self.assertTrue(response.content.startswith(b"%PDF"))
        paciente_repo.get_by_id.assert_called_once_with(id=1)
        rehabilitacion_repo.get_by_paciente_id_item.assert_called_once_with(
            id_paciente=1,
        )


class WriteEndpointMethodTests(SimpleTestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.user = SimpleNamespace(is_authenticated=True, is_superuser=True)

    def assert_get_not_allowed(self, view_class, **view_kwargs):
        request = self.factory.get("/")
        request.user = self.user

        response = view_class.as_view()(request, id=1, **view_kwargs)

        self.assertEqual(response.status_code, 405)

    def test_turno_delete_rejects_get(self):
        self.assert_get_not_allowed(TurnoDelete)

    def test_agenda_delete_rejects_get(self):
        self.assert_get_not_allowed(AgendaRehabDelete)

    def test_disponibilidad_delete_rejects_get(self):
        self.assert_get_not_allowed(DisponibilidadProfesionalRehabDelete)

    def test_rehab_patient_delete_rejects_get(self):
        self.assert_get_not_allowed(PacienteRehabDelete)

    def test_fisiatria_patient_delete_rejects_get(self):
        self.assert_get_not_allowed(PacienteFisiatriaDelete)

    def test_gym_agenda_delete_rejects_get(self):
        self.assert_get_not_allowed(AgendaDelete)

    def test_gym_patient_delete_rejects_get(self):
        self.assert_get_not_allowed(PacienteDelete)

    def assert_redirect_from_existent_accepts_post(
        self,
        view_class,
        repo_path,
        expected_url,
    ):
        request = self.factory.post("/", {"dni": "12345678"})
        request.user = self.user

        with patch(repo_path, return_value=SimpleNamespace(id=42)) as get_by_dni:
            response = view_class.as_view()(request)

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, expected_url)
        get_by_dni.assert_called_once_with(numero_dni=12345678)

    def test_gym_patient_redirect_from_existent_accepts_post(self):
        self.assert_redirect_from_existent_accepts_post(
            PacienteRedirectFromExistent,
            "administracion.views.pacientes.pacienteRepo.get_by_dni",
            "/administracion/42/paciente_detail/",
        )

    def test_rehab_patient_redirect_from_existent_accepts_post(self):
        self.assert_redirect_from_existent_accepts_post(
            PacienteRehabRedirectFromExistent,
            "rehabilitacion.views.pacientes_rehab.pacienteRepo.get_by_dni",
            "/rehabilitacion/pacientes/detail/42",
        )

    def test_fisiatria_patient_redirect_from_existent_accepts_post(self):
        self.assert_redirect_from_existent_accepts_post(
            PacienteFisiatriaRedirectFromExistent,
            "rehabilitacion.views.pacitentes_fisiatria.pacienteRepo.get_by_dni",
            "/rehabilitacion/pacientes/fisiatria/detail/42",
        )


class LockErrorMiddlewareTests(SimpleTestCase):
    def setUp(self):
        try:
            from gym.middleware import WriteDatabaseInstrumentationMiddleware
        except ImportError as exc:
            self.fail(f"No se pudo importar el middleware de escrituras: {exc}")

        self.middleware_class = WriteDatabaseInstrumentationMiddleware
        self.factory = RequestFactory()

    def test_lock_wait_timeout_returns_retryable_503(self):
        request = self.factory.post("/rehabilitacion/turnos/create/")
        request.user = SimpleNamespace(
            is_authenticated=True,
            pk=7,
            get_username=lambda: "operador",
        )
        middleware = self.middleware_class(lambda request: HttpResponse())

        response = middleware.process_exception(
            request,
            OperationalError(1205, "Lock wait timeout exceeded"),
        )

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response["Retry-After"], "1")

    def test_deadlock_returns_retryable_503(self):
        request = self.factory.post("/rehabilitacion/turnos/update/1/")
        request.user = SimpleNamespace(
            is_authenticated=True,
            pk=7,
            get_username=lambda: "operador",
        )
        middleware = self.middleware_class(lambda request: HttpResponse())

        response = middleware.process_exception(
            request,
            OperationalError(1213, "Deadlock found"),
        )

        self.assertEqual(response.status_code, 503)


class RehabilitationFormValidationTests(TestCase):
    def test_alta_create_form_rejects_dates_before_1900(self):
        form = AltaCreateForm(
            data={
                "fecha": "1899-12-31",
                "id_paciente_rehabilitacion": "1",
                "tipos_discapacidad": [],
                "diagnosticos_etiologicos": [],
            }
        )

        self.assertFalse(form.is_valid())
        self.assertIn("fecha", form.errors)


class CriticalWriteIdempotencyTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        from django.contrib.auth.models import User

        cls.user = User.objects.create_user(username="writer", password="test")
        pais = Pais.objects.create(nombre="Argentina")
        provincia = Provincia.objects.create(nombre="Cordoba", pais=pais)
        localidad = Localidad.objects.create(nombre="Rio Cuarto", provincia=provincia)
        obra_social = ObraSocial.objects.create(nombre="Particular")
        estado_civil = EstadoCivil.objects.create(nombre="Soltero")
        sexo = Sexo.objects.create(nombre="Masculino")
        cls.paciente = Paciente.objects.create(
            nombre="Paciente",
            apellido="Prueba",
            numero_dni="12345678",
            fecha_nacimiento=date(1990, 1, 1),
            id_usuario=cls.user,
            id_localidad=localidad,
            id_obra_social=obra_social,
            id_estado_civil=estado_civil,
            id_sexo=sexo,
        )
        cls.profesional = Profesional.objects.create(
            nombre="Profesional",
            apellido="Prueba",
            numero_dni="87654321",
            matricula="MP-1",
            fecha_nacimiento=date(1980, 1, 1),
            id_usuario=cls.user,
            id_localidad=localidad,
            id_sexo=sexo,
        )
        cls.tratamiento = Tratamiento.objects.create(nombre="Kinesiologia")
        cls.area = Area.objects.create(nombre="Rehabilitacion")

    def test_repeated_request_token_creates_one_turno(self):
        token = uuid4()
        repository = TurnoRepository()
        values = {
            "paciente": self.paciente,
            "profesional": self.profesional,
            "tratamiento": self.tratamiento,
            "fecha": date(2026, 8, 10),
            "hora": time(9, 0),
            "motivo": "CONTROL",
            "request_token": token,
        }

        first = repository.create(**values)
        second = repository.create(**values)

        self.assertEqual(first.pk, second.pk)
        self.assertEqual(Turno.objects.filter(request_token=token).count(), 1)

    def test_turno_has_query_indexes_for_profesional_and_paciente(self):
        index_names = {index.name for index in Turno._meta.indexes}

        self.assertIn("turno_prof_fecha_idx", index_names)
        self.assertIn("turno_pac_fecha_idx", index_names)

    def test_repeated_patient_creation_reuses_dni_and_area(self):
        repository = PacienteRepository()
        values = {
            "id_area": self.area,
            "id_usuario": self.user,
            "nombre": "OTRO",
            "apellido": "PACIENTE",
            "numero_dni": "11112222",
            "fecha_nacimiento": date(1991, 2, 2),
            "id_obra_social": self.paciente.id_obra_social,
            "id_estado_civil": self.paciente.id_estado_civil,
            "id_sexo": self.paciente.id_sexo,
            "id_localidad": self.paciente.id_localidad,
        }

        first, first_area_created = repository.create_in_area(**values)
        second, second_area_created = repository.create_in_area(**values)

        self.assertTrue(first_area_created)
        self.assertFalse(second_area_created)


class DisponibilidadProfesionalRehabRepositoryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(username="rehab", password="test")
        pais = Pais.objects.create(nombre="Argentina")
        provincia = Provincia.objects.create(nombre="Cordoba", pais=pais)
        localidad = Localidad.objects.create(nombre="Rio Cuarto", provincia=provincia)
        obra_social = ObraSocial.objects.create(nombre="Particular")
        estado_civil = EstadoCivil.objects.create(nombre="Soltero")
        sexo = Sexo.objects.create(nombre="Femenino")
        cls.area = Area.objects.create(nombre="Rehabilitacion")
        cls.dia_lunes = Dia.objects.create(nombre="Lunes")
        cls.dia_martes = Dia.objects.create(nombre="Martes")
        cls.paciente = Paciente.objects.create(
            nombre="Paciente",
            apellido="Agenda",
            numero_dni="22333444",
            fecha_nacimiento=date(1992, 1, 1),
            id_usuario=cls.user,
            id_localidad=localidad,
            id_obra_social=obra_social,
            id_estado_civil=estado_civil,
            id_sexo=sexo,
        )
        cls.profesional = Profesional.objects.create(
            nombre="Profesional",
            apellido="Agenda",
            numero_dni="33444555",
            matricula="MP-2",
            fecha_nacimiento=date(1982, 1, 1),
            id_usuario=cls.user,
            id_localidad=localidad,
            id_sexo=sexo,
        )
        cls.tratamiento = Tratamiento.objects.create(nombre="Terapia")
        cls.paciente_area = PacienteArea.objects.create(
            id_area=cls.area,
            id_paciente=cls.paciente,
            id_usuario=cls.user,
        )
        cls.profesional_area = ProfesionalArea.objects.create(
            id_area=cls.area,
            id_profesional=cls.profesional,
            id_usuario=cls.user,
        )

    def setUp(self):
        self.repository = DisponibilidadProfesionalRehabRepository()

    def test_bypasses_disponibilidad_when_profesional_has_no_records(self):
        permitido = self.repository.is_agenda_within_disponibilidad(
            id_profesional_area=self.profesional_area.id,
            id_dia=self.dia_lunes,
            fecha=date(2026, 9, 7),
            hora_inicio=time(7, 0),
            hora_fin=time(8, 0),
        )

        self.assertTrue(permitido)

    def test_accepts_agenda_fully_inside_existing_disponibilidad(self):
        self.create_disponibilidad(self.dia_lunes, time(8, 0), time(12, 0))

        permitido = self.repository.is_agenda_within_disponibilidad(
            id_profesional_area=self.profesional_area.id,
            id_dia=self.dia_lunes,
            fecha=date(2026, 9, 7),
            hora_inicio=time(9, 0),
            hora_fin=time(10, 0),
        )

        self.assertTrue(permitido)

    def test_rejects_agenda_outside_existing_disponibilidad(self):
        self.create_disponibilidad(self.dia_lunes, time(8, 0), time(12, 0))

        permitido = self.repository.is_agenda_within_disponibilidad(
            id_profesional_area=self.profesional_area.id,
            id_dia=self.dia_lunes,
            fecha=date(2026, 9, 7),
            hora_inicio=time(11, 30),
            hora_fin=time(12, 30),
        )

        self.assertFalse(permitido)

    def test_updates_existing_disponibilidad(self):
        disponibilidad = self.create_disponibilidad(self.dia_lunes, time(8, 0), time(12, 0))

        actualizada = self.repository.update(
            disponibilidad=disponibilidad,
            id_dia=self.dia_martes,
            hora_inicio=time(14, 0),
            hora_fin=time(18, 0),
            fecha_inicio=date(2026, 2, 1),
            fecha_fin=date(2026, 12, 31),
        )

        self.assertEqual(actualizada.pk, disponibilidad.pk)
        disponibilidad.refresh_from_db()
        self.assertEqual(disponibilidad.id_dia, self.dia_martes)
        self.assertEqual(disponibilidad.hora_inicio, time(14, 0))
        self.assertEqual(disponibilidad.hora_fin, time(18, 0))
        self.assertEqual(disponibilidad.fecha_inicio, date(2026, 2, 1))
        self.assertEqual(disponibilidad.fecha_fin, date(2026, 12, 31))

    def create_disponibilidad(self, dia, hora_inicio, hora_fin):
        return DisponibilidadProfesionalRehab.objects.create(
            id_profesional_area=self.profesional_area,
            id_dia=dia,
            hora_inicio=hora_inicio,
            hora_fin=hora_fin,
            fecha_inicio=date(2026, 1, 1),
            id_usuario=self.user,
        )
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(Paciente.objects.filter(numero_dni="11112222").count(), 1)
        self.assertEqual(
            PacienteArea.objects.filter(
                id_paciente=first,
                id_area=self.area,
            ).count(),
            1,
        )


    def test_patient_area_list_preloads_related_display_fields(self):
        PacienteArea.objects.create(
            id_paciente=self.paciente,
            id_area=self.area,
            id_usuario=self.user,
        )

        with self.assertNumQueries(1):
            pacientes = list(
                PacienteRepository().filter_pacientes_area(state=True, id_area=self.area.id)
            )
            [(paciente.id_obra_social, paciente.id_sexo.nombre) for paciente in pacientes]


class RequestTimingMiddlewareTests(SimpleTestCase):
    @override_settings(
        REQUEST_INSTRUMENTATION_ENABLED=True,
        SLOW_REQUEST_LOG_MS=0,
        SLOW_REQUEST_WATCHDOG_ENABLED=False,
    )
    def test_get_request_is_logged_when_slow(self):
        from gym.middleware import WriteDatabaseInstrumentationMiddleware

        request = RequestFactory().get("/rehabilitacion/")
        middleware = WriteDatabaseInstrumentationMiddleware(lambda request: HttpResponse())

        with self.assertLogs("cermed.request_timing", level="WARNING") as logs:
            response = middleware(request)

        self.assertEqual(response.status_code, 200)
        self.assertIn("[SLOW-REQUEST] finish", logs.output[0])
        self.assertIn("method=GET", logs.output[0])

    def test_watchdog_logs_current_thread_stack_once(self):
        from gym.slow_requests import ActiveRequestRegistry

        registry = ActiveRequestRegistry()
        registry._active["request-1"] = {
            "pid": os.getpid(),
            "thread_id": threading.get_ident(),
            "method": "GET",
            "path": "/rehabilitacion/",
            "view": "rehabilitacion.views.inicio.index.IndexView",
            "started_at": monotonic() - 11,
            "stack_after_ms": 10000,
            "stack_logged": False,
        }

        with self.assertLogs("cermed.request_timing", level="WARNING") as logs:
            registry.emit_overdue_stacks()
            registry.emit_overdue_stacks()

        self.assertEqual(len(logs.output), 1)
        self.assertIn("request_id=request-1", logs.output[0])
        self.assertTrue(registry._active["request-1"]["stack_logged"])


class AgendaPacienteRehabUpdateTests(SimpleTestCase):
    def test_post_without_session_return_path_redirects_to_patient_agenda(self):
        agenda = SimpleNamespace(
            id_paciente_area=SimpleNamespace(id_paciente_id=42),
            fecha=date(2026, 10, 24),
        )
        form = SimpleNamespace(
            is_valid=lambda: True,
            cleaned_data={
                "hora_inicio": time(9, 0),
                "hora_fin": time(10, 0),
                "id_dia": SimpleNamespace(id=1),
                "observaciones": "control",
            },
        )
        request = SimpleNamespace(
            POST={"id_tratamiento": "1", "profesional": "2"},
            session={},
        )

        with patch("rehabilitacion.views.agenda.AgendaRehabUpdateForm", return_value=form), \
             patch("rehabilitacion.views.agenda.agendaRehabRepo.get_by_id", return_value=agenda), \
             patch("rehabilitacion.views.agenda.tratamientoRepo.filter_by_id", return_value=SimpleNamespace(id=1)), \
             patch("rehabilitacion.views.agenda.profesionalRepo.filter_by_id", return_value=SimpleNamespace(id=2)), \
             patch("rehabilitacion.views.agenda.profesionalAreaRepo.filter_by_profesional_id", return_value=SimpleNamespace(id=3)), \
             patch("rehabilitacion.views.agenda.agendaRehabRepo.update"), \
             patch("rehabilitacion.views.agenda.validar_agenda_en_disponibilidad", return_value=True):
            response = AgendaPacienteRehabUpdate().post(request, id=11)

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, "/rehabilitacion/agenda_paciente_rehab/42")

    def test_post_without_profesional_renders_error_instead_of_500(self):
        agenda = SimpleNamespace(
            id_paciente_area=SimpleNamespace(
                id_paciente=SimpleNamespace(nombre="Paciente", apellido="Test"),
                id_paciente_id=42,
            ),
            id_profesional_area=SimpleNamespace(id_profesional=SimpleNamespace(id=2)),
            id_tratamiento_rehab=SimpleNamespace(id=1),
        )
        form = SimpleNamespace(
            is_valid=lambda: True,
            cleaned_data={
                "hora_inicio": time(9, 0),
                "hora_fin": time(10, 0),
                "id_dia": SimpleNamespace(id=1),
                "observaciones": "control",
            },
        )
        request = SimpleNamespace(
            POST={},
            session={},
        )

        with patch("rehabilitacion.views.agenda.AgendaRehabUpdateForm", return_value=form), \
             patch("rehabilitacion.views.agenda.agendaRehabRepo.get_by_id", return_value=agenda), \
             patch("rehabilitacion.views.agenda.tratamientoRepo.filter_by_id", return_value=None), \
             patch("rehabilitacion.views.agenda.profesionalRepo.filter_by_id", return_value=None), \
             patch("rehabilitacion.views.agenda.agendaRehabRepo.update") as update_mock, \
             patch("rehabilitacion.views.agenda.render", return_value=HttpResponse("error")) as render_mock:
            response = AgendaPacienteRehabUpdate().post(request, id=11)

        self.assertEqual(response.status_code, 200)
        self.assertFalse(update_mock.called)
        context = render_mock.call_args[0][2]
        self.assertEqual(
            context["error_message"],
            'Debe seleccionar un tratamiento y un profesional de Rehabilitación.',
        )

    def test_post_with_invalid_form_renders_error_instead_of_500(self):
        agenda = SimpleNamespace(
            id_paciente_area=SimpleNamespace(
                id_paciente=SimpleNamespace(nombre="Paciente", apellido="Test"),
                id_paciente_id=42,
            ),
            id_profesional_area=SimpleNamespace(id_profesional=SimpleNamespace(id=2)),
            id_tratamiento_rehab=SimpleNamespace(id=1),
        )
        form = SimpleNamespace(
            is_valid=lambda: False,
            cleaned_data={},
        )
        request = SimpleNamespace(
            POST={},
            session={},
        )

        with patch("rehabilitacion.views.agenda.AgendaRehabUpdateForm", return_value=form), \
             patch("rehabilitacion.views.agenda.agendaRehabRepo.get_by_id", return_value=agenda), \
             patch("rehabilitacion.views.agenda.agendaRehabRepo.update") as update_mock, \
             patch("rehabilitacion.views.agenda.render", return_value=HttpResponse("error")) as render_mock:
            response = AgendaPacienteRehabUpdate().post(request, id=11)

        self.assertEqual(response.status_code, 200)
        self.assertFalse(update_mock.called)
        context = render_mock.call_args[0][2]
        self.assertEqual(context["error_message"], None)


class AgendaProfesionalRehabTests(SimpleTestCase):
    def setUp(self):
        self.request = SimpleNamespace(
            path="/rehabilitacion/profesionales/agenda/3/",
            session={},
        )

    def test_get_without_profesional_redirects_to_error(self):
        with patch("rehabilitacion.views.agenda.profesionalRepo.get_by_id", return_value=None):
            response = AgendaProfesionalRehab().get(self.request, id=99)

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, "/error/")

    def test_get_without_profesional_area_redirects_to_error(self):
        profesional = SimpleNamespace(id=3)

        with patch("rehabilitacion.views.agenda.profesionalRepo.get_by_id", return_value=profesional), \
             patch("rehabilitacion.views.agenda.profesionalAreaRepo.filter_by_profesional_id", return_value=None):
            response = AgendaProfesionalRehab().get(self.request, id=3)

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, "/error/")

    def test_pdf_without_profesional_redirects_to_error(self):
        with patch("rehabilitacion.views.agenda.profesionalRepo.get_by_id", return_value=None):
            response = AgendaProfesionalRehabToPDF().get(self.request, id=99)

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, "/error/")

    def test_pdf_without_profesional_area_redirects_to_error(self):
        profesional = SimpleNamespace(id=3)

        with patch("rehabilitacion.views.agenda.profesionalRepo.get_by_id", return_value=profesional), \
             patch("rehabilitacion.views.agenda.profesionalAreaRepo.filter_by_profesional_id", return_value=None):
            response = AgendaProfesionalRehabToPDF().get(self.request, id=3)

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, "/error/")


@override_settings(DEBUG=True)
class AgendaProfesionalRehabQueryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.factory = RequestFactory()
        cls.user = User.objects.create_user(username="agenda-profesional-query")
        Group.objects.create(name="Rehabilitación")
        Group.objects.create(name="Profesional")

        cls.area = Area.objects.create(id=2, nombre="Rehabilitacion")
        cls.dias = [
            Dia.objects.create(id=dia_id, nombre=nombre)
            for dia_id, nombre in (
                (1, "Lunes"),
                (2, "Martes"),
                (3, "Miércoles"),
                (4, "Jueves"),
                (5, "Viernes"),
            )
        ]
        tratamiento = Tratamiento.objects.create(nombre="Kinesiologia")
        profesional = Profesional.objects.create(
            nombre="Ana",
            apellido="Rehab",
            numero_dni="11111111",
            matricula="MP1",
            fecha_nacimiento=date(1985, 1, 1),
            id_usuario=cls.user,
        )
        cls.profesional_area = ProfesionalArea.objects.create(
            id_area=cls.area,
            id_profesional=profesional,
            id_usuario=cls.user,
        )
        cls.agenda_defaults = {
            "fecha": date(2026, 1, 1),
            "hora_inicio": time(8, 0),
            "hora_fin": time(9, 0),
            "id_tratamiento_rehab": tratamiento,
            "id_profesional_area": cls.profesional_area,
            "tiempo": 1,
            "id_usuario": cls.user,
        }

    def create_agendas(self, count):
        for index in range(count):
            paciente = Paciente.objects.create(
                nombre=f"Paciente{index}",
                apellido=f"Apellido{index}",
                numero_dni=f"{index:08d}",
                fecha_nacimiento=date(1990, 1, 1),
                id_usuario=self.user,
            )
            paciente_area = PacienteArea.objects.create(
                id_area=self.area,
                id_paciente=paciente,
                id_usuario=self.user,
            )
            AgendaRehab.objects.create(
                **self.agenda_defaults,
                id_paciente_area=paciente_area,
                id_dia=self.dias[index % len(self.dias)],
            )

    def agenda_query_count(self):
        request = self.factory.get(
            f"/rehabilitacion/agenda_profesional_rehab/{self.profesional_area.id_profesional_id}"
        )
        request.user = self.user
        request.session = {}

        with CaptureQueriesContext(connection) as captured:
            response = AgendaProfesionalRehab().get(
                request,
                id=self.profesional_area.id_profesional_id,
            )

        self.assertEqual(response.status_code, 200)
        return len(captured)

    def test_query_count_does_not_grow_per_agenda_row(self):
        self.create_agendas(1)
        one_row_queries = self.agenda_query_count()

        AgendaRehab.objects.all().delete()
        self.create_agendas(6)
        six_row_queries = self.agenda_query_count()

        self.assertLessEqual(six_row_queries - one_row_queries, 2)



class RehabPatientDetailQueryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        from django.contrib.auth.models import User

        cls.user = User.objects.create_user(username="rehab-detail-query")
        pais = Pais.objects.create(nombre="Argentina")
        provincia = Provincia.objects.create(nombre="Cordoba", pais=pais)
        localidad = Localidad.objects.create(nombre="Rio Cuarto", provincia=provincia)
        obra_social = ObraSocial.objects.create(nombre="Particular")
        estado_civil = EstadoCivil.objects.create(nombre="Soltero")
        sexo = Sexo.objects.create(nombre="Masculino")
        paciente = Paciente.objects.create(
            nombre="Paciente",
            apellido="Detalle",
            numero_dni="55667788",
            fecha_nacimiento=date(1990, 1, 1),
            id_usuario=cls.user,
            id_localidad=localidad,
            id_obra_social=obra_social,
            id_estado_civil=estado_civil,
            id_sexo=sexo,
        )
        area = Area.objects.create(nombre="Rehabilitacion")
        paciente_area = PacienteArea.objects.create(
            id_paciente=paciente,
            id_area=area,
            id_usuario=cls.user,
        )
        rehabilitacion = PacienteRehabilitacion.objects.create(
            id_paciente_area=paciente_area,
            id_estado_certificado=EstadoCertificado.objects.create(nombre="SI"),
            id_derivador=Derivador.objects.create(
                nombre="Derivador",
                id_usuario=cls.user,
            ),
            id_obra_social=obra_social,
            id_conocer=Conocer.objects.create(nombre="Redes"),
            id_usuario=cls.user,
        )
        alta = Alta.objects.create(
            fecha=date(2026, 1, 1),
            id_paciente_rehabilitacion=rehabilitacion,
        )
        tipo = TipoDiscapacidad.objects.create(nombre="Motora")
        etiologico = DiagnosticoEtiologico.objects.create(nombre="Origen")
        funcional = DiagnosticoFuncional.objects.create(nombre="Funcion")
        AltaTipoDiscapacidad.objects.create(
            id_alta=alta,
            id_tipo_discapacidad=tipo,
            id_usuario=cls.user,
        )
        AltaEtiologico.objects.create(
            id_alta=alta,
            id_diagnostico_etiologico=etiologico,
            id_usuario=cls.user,
        )
        AltaFuncional.objects.create(
            id_alta=alta,
            id_diagnostico_funcional=funcional,
            id_usuario=cls.user,
        )
        cls.rehabilitacion = rehabilitacion

    def test_detail_prefetches_all_alta_relations_with_constant_queries(self):
        with self.assertNumQueries(4):
            altas = list(
                AltaRepository().filter_for_patient_detail(
                    self.rehabilitacion.id,
                )
            )
            [
                (
                    alta.altas_tipo_discapacidad[0].id_tipo_discapacidad.nombre,
                    alta.altas_etiologicos[0].id_diagnostico_etiologico.nombre,
                    alta.altas_funcionales[0].id_diagnostico_funcional.nombre,
                )
                for alta in altas
            ]


class PacienteRehabilitacionSituacionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        from django.contrib.auth.models import User

        cls.user = User.objects.create_user(username="situacion-rehab")
        pais = Pais.objects.create(nombre="Argentina")
        provincia = Provincia.objects.create(nombre="Cordoba", pais=pais)
        localidad = Localidad.objects.create(nombre="Rio Cuarto", provincia=provincia)
        cls.obra_social = ObraSocial.objects.create(nombre="Particular")
        estado_civil = EstadoCivil.objects.create(nombre="Soltero")
        sexo = Sexo.objects.create(nombre="Masculino")
        paciente = Paciente.objects.create(
            nombre="Paciente",
            apellido="Situacion",
            numero_dni="99112233",
            fecha_nacimiento=date(1990, 1, 1),
            id_usuario=cls.user,
            id_localidad=localidad,
            id_obra_social=cls.obra_social,
            id_estado_civil=estado_civil,
            id_sexo=sexo,
        )
        cls.area = Area.objects.create(nombre="Rehabilitacion")
        cls.paciente_area = PacienteArea.objects.create(
            id_paciente=paciente,
            id_area=cls.area,
            id_usuario=cls.user,
        )
        cls.estado_certificado = EstadoCertificado.objects.create(nombre="SI")
        cls.derivador = Derivador.objects.create(
            nombre="Derivador",
            id_usuario=cls.user,
        )
        cls.conocer = Conocer.objects.create(nombre="Redes")

    def create_rehabilitacion(self):
        return PacienteRehabilitacionRepository().create(
            id_paciente_area=self.paciente_area,
            nombre_tutor="NO",
            celular_tutor="",
            hijos=0,
            id_estado_certificado=self.estado_certificado,
            vencimiento_certificado=None,
            fecha_junta=None,
            ven_presupuesto=False,
            vencimiento_presupuesto=None,
            id_derivador=self.derivador,
            puerto_esperanza=False,
            id_obra_social=self.obra_social,
            numero_afiliado="0",
            id_conocer=self.conocer,
            id_usuario=self.user,
            diagnosticoCUD="",
            pre_ingreso=False,
        )

    def test_create_rehabilitacion_creates_initial_situacion(self):
        rehabilitacion = self.create_rehabilitacion()

        situacion = PacienteRehabilitacionSituacion.objects.get(
            idpacienterehabilitacion=rehabilitacion,
        )

        self.assertEqual(situacion.idsituacion_id, 1)
        self.assertEqual(situacion.idsituacion.nombre, "Carga inicial")

    def test_get_ultima_orders_by_fecha_and_id(self):
        rehabilitacion = self.create_rehabilitacion()
        segunda_situacion = Situacion.objects.create(nombre="En tratamiento")
        fecha = timezone.now()
        primera = PacienteRehabilitacionSituacion.objects.create(
            idpacienterehabilitacion=rehabilitacion,
            idsituacion=segunda_situacion,
            fecha=fecha,
        )
        ultima = PacienteRehabilitacionSituacion.objects.create(
            idpacienterehabilitacion=rehabilitacion,
            idsituacion=segunda_situacion,
            fecha=fecha,
            observaciones="Última por id",
        )

        resultado = PacienteRehabilitacionSituacionRepository().get_ultima(
            id_paciente_rehabilitacion=rehabilitacion.id,
        )

        self.assertLess(primera.id, ultima.id)
        self.assertEqual(resultado.id, ultima.id)

    def test_patient_export_queryset_includes_latest_situacion(self):
        rehabilitacion = self.create_rehabilitacion()
        alta_situacion = Situacion.objects.create(nombre="Alta en seguimiento")
        PacienteRehabilitacionSituacion.objects.create(
            idpacienterehabilitacion=rehabilitacion,
            idsituacion=alta_situacion,
            fecha=timezone.now(),
        )

        paciente = (
            PacienteRepository()
            .filter_pacientes_area_for_export(state=True, id_area=self.area.id)
            .get(pk=self.paciente_area.id_paciente_id)
        )

        self.assertEqual(paciente.ultima_situacion, "Alta en seguimiento")

    def test_update_situacion_changes_expediente_fecha_and_observaciones(self):
        rehabilitacion = self.create_rehabilitacion()
        nueva_situacion = Situacion.objects.create(nombre="Pendiente auditoria")
        paciente_situacion = PacienteRehabilitacionSituacion.objects.get(
            idpacienterehabilitacion=rehabilitacion,
        )
        nueva_fecha = timezone.now()

        PacienteRehabilitacionSituacionRepository().update(
            paciente_situacion=paciente_situacion,
            idsituacion=nueva_situacion,
            fecha=nueva_fecha,
            observaciones="Expediente observado",
        )
        paciente_situacion.refresh_from_db()

        self.assertEqual(paciente_situacion.idsituacion, nueva_situacion)
        self.assertEqual(paciente_situacion.fecha, nueva_fecha)
        self.assertEqual(paciente_situacion.observaciones, "Expediente observado")

    def test_delete_situacion_removes_history_item(self):
        rehabilitacion = self.create_rehabilitacion()
        paciente_situacion = PacienteRehabilitacionSituacion.objects.get(
            idpacienterehabilitacion=rehabilitacion,
        )

        PacienteRehabilitacionSituacionRepository().delete(
            paciente_situacion=paciente_situacion,
        )

        self.assertFalse(
            PacienteRehabilitacionSituacion.objects.filter(
                id=paciente_situacion.id,
            ).exists()
        )

    def test_patient_list_queryset_includes_latest_situacion_for_filtering_and_ordering(self):
        rehabilitacion = self.create_rehabilitacion()
        alta_situacion = Situacion.objects.create(nombre="Alta en seguimiento")
        PacienteRehabilitacionSituacion.objects.create(
            idpacienterehabilitacion=rehabilitacion,
            idsituacion=alta_situacion,
            fecha=timezone.now(),
        )

        pacientes = (
            PacienteRepository()
            .filter_pacientes_area_with_ultima_situacion(state=True, id_area=self.area.id)
            .filter(ultima_situacion_id=alta_situacion.pk)
            .order_by("ultima_situacion")
        )

        paciente = pacientes.get(pk=self.paciente_area.id_paciente_id)
        self.assertEqual(paciente.ultima_situacion, "Alta en seguimiento")

    def test_patient_list_rejects_invalid_ordering(self):
        view = PacientesRehabList()
        request = RequestFactory().get("/", {"ordering": "no_existe"})

        self.assertEqual(view.get_ordering(request), "apellido")


class PacientesRehabProfesionalTests(SimpleTestCase):
    def get_context(self, params, profesional=True):
        request = RequestFactory().get("/", params)
        request.user = MagicMock()
        request.user.groups.filter.return_value.exists.return_value = profesional
        with patch(
            "rehabilitacion.views.pacientes_rehab.pacienteRepo.filter_pacientes_area_with_ultima_situacion",
            return_value=Paciente.objects.all(),
        ), patch("rehabilitacion.views.pacientes_rehab.render") as render:
            PacientesRehabList().get(request, "True")
        return render.call_args.args[2]

    def test_profesional_requires_nonblank_search(self):
        for params in ({}, {"apellido": "  "}, {"id_sexo": "1"}, {"ordering": "nombre"}):
            with self.subTest(params=params):
                context = self.get_context(params)
                self.assertEqual(list(context["pacientes"]), [])
                self.assertIsNone(context["pacientes_count"])
                self.assertEqual(set(context["form"].fields), {"apellido", "numero_dni"})

    def test_profesional_search_ignores_other_filters(self):
        for field in ("apellido", "numero_dni"):
            with self.subTest(field=field):
                context = self.get_context({field: " Perez ", "id_sexo": "invalid"})
                self.assertTrue(context["form"].is_valid())
                self.assertEqual(context["form"].cleaned_data[field], "Perez")
                self.assertFalse(context["pacientes"].query.is_empty())


class ResumenAsistenciasTests(TestCase):
    setUpTestData = classmethod(AgendaProfesionalRehabQueryTests.setUpTestData.__func__)
    create_agendas = AgendaProfesionalRehabQueryTests.create_agendas

    def test_hours_are_independent_inclusive_and_keep_inactive_agendas(self):
        from decimal import Decimal
        from rehabilitacion.models import AsistenciaRehab, AsistenciaRehabTeorica
        from rehabilitacion.services.resumen_asistencias import resumen_asistencias_pacientes

        self.create_agendas(2)
        agenda = AgendaRehab.objects.first()
        agenda.activo = False
        agenda.tiempo = Decimal("1.50")
        agenda.save()
        for model, days in (
            (AsistenciaRehabTeorica, [1, 30]),
            (AsistenciaRehab, [1, 15, 30]),
        ):
            for day in days:
                record = model.objects.create(id_agenda_rehab=agenda)
                model.objects.filter(pk=record.pk).update(fecha=date(2026, 11, day))
            outside = model.objects.create(id_agenda_rehab=agenda)
            model.objects.filter(pk=outside.pk).update(fecha=date(2026, 12, 1))
        with self.assertNumQueries(4):
            rows = resumen_asistencias_pacientes(date(2026, 11, 1), date(2026, 11, 30))
        self.assertEqual(rows[0]["horas_teoricas"], Decimal("3.00"))
        self.assertEqual(rows[0]["horas_reales"], Decimal("4.50"))
        self.assertEqual(rows[0]["porcentaje"], 150)
        self.assertEqual(rows[0]["color"], "success")
        self.assertIsNone(rows[1]["porcentaje"])


class ResumenAsistenciasViewTests(SimpleTestCase):
    @patch("rehabilitacion.views.pacientes_rehab.resumen_asistencias_pacientes", return_value=[])
    @patch("rehabilitacion.views.pacientes_rehab.date", wraps=date)
    def test_default_month_and_invalid_range(self, today, summary):
        from rehabilitacion.views.pacientes_rehab import ResumenAsistenciasPacientesRehab

        today.today.return_value = date(2026, 11, 15)
        request = RequestFactory().get("/")
        request.user = SimpleNamespace(is_authenticated=True, is_superuser=True)
        response = ResumenAsistenciasPacientesRehab.as_view()(request)
        self.assertEqual(response.status_code, 200)
        summary.assert_called_once_with(fecha_desde=date(2026, 11, 1), fecha_hasta=date(2026, 11, 30))
        summary.reset_mock()
        request = RequestFactory().get("/", {"fecha_desde": "2026-11-30", "fecha_hasta": "2026-11-01"})
        request.user = SimpleNamespace(is_authenticated=True, is_superuser=True)
        response = ResumenAsistenciasPacientesRehab.as_view()(request)
        summary.assert_not_called()
        self.assertContains(response, "La fecha desde debe ser anterior")

    @patch("rehabilitacion.views.pacientes_rehab.resumen_asistencias_pacientes")
    def test_sorting_headers_preserve_dates_and_toggle_direction(self, summary):
        from rehabilitacion.views.pacientes_rehab import ResumenAsistenciasPacientesRehab

        rows = [
            dict(id=1, apellido="Zeta", nombre="Ana", horas_teoricas=10, horas_reales=2, porcentaje=20),
            dict(id=2, apellido="Alfa", nombre="Eva", horas_teoricas=5, horas_reales=4, porcentaje=80),
            dict(id=3, apellido="Beta", nombre="Luis", horas_teoricas=0, horas_reales=0, porcentaje=None),
        ]
        for ordering, expected in (
            ("paciente", [2, 3, 1]), ("-paciente", [1, 3, 2]),
            ("horas_teoricas", [3, 2, 1]), ("-horas_teoricas", [1, 2, 3]),
            ("horas_reales", [3, 1, 2]), ("-horas_reales", [2, 1, 3]),
            ("porcentaje", [1, 2, 3]), ("-porcentaje", [2, 1, 3]),
            ("invalido", [2, 3, 1]),
        ):
            with self.subTest(ordering=ordering):
                summary.return_value = rows.copy()
                request = RequestFactory().get("/", {
                    "ordering": ordering, "fecha_desde": "2026-11-01", "fecha_hasta": "2026-11-30",
                })
                with patch("rehabilitacion.views.pacientes_rehab.render") as render:
                    ResumenAsistenciasPacientesRehab().get(request)
                context = render.call_args.args[2]
                self.assertEqual([row["id"] for row in context["pacientes"]], expected)
                html = render_to_string("pacientes_rehab/resumen_asistencias.html", context)
                self.assertIn("fecha_desde=2026-11-01&amp;fecha_hasta=2026-11-30", html)
                current = context["ordering"]
                header = next(item for item in context["encabezados"] if item["direccion"] != "none")
                self.assertIn("ordering=" + (current[1:] if current.startswith("-") else "-" + current), header["url"])

    @patch("rehabilitacion.views.pacientes_rehab.resumen_asistencias_pacientes")
    def test_excel_preserves_range_order_and_numeric_values(self, summary):
        from io import BytesIO
        from zipfile import ZipFile
        from xml.etree import ElementTree as ET
        from rehabilitacion.views.pacientes_rehab import ResumenAsistenciasPacientesRehab

        summary.return_value = [
            dict(id=1, apellido="Perez", nombre="Ana", horas_teoricas=10, horas_reales=2, porcentaje=20),
            dict(id=2, apellido="Lopez", nombre="Eva", horas_teoricas=5, horas_reales=4, porcentaje=80),
            dict(id=3, apellido="Diaz", nombre="Luis", horas_teoricas=0, horas_reales=0, porcentaje=None),
        ]
        params = dict(fecha_desde="2026-11-05", fecha_hasta="2026-11-20", ordering="-porcentaje")
        request = RequestFactory().get("/", params)
        with patch("rehabilitacion.views.pacientes_rehab.render") as render:
            ResumenAsistenciasPacientesRehab().get(request)
        context = render.call_args.args[2]
        self.assertIn("fecha_desde=2026-11-05&fecha_hasta=2026-11-20&ordering=-porcentaje&export=xlsx", context["export_url"])
        request = RequestFactory().get("/", dict(params, export="xlsx"))
        request.user = SimpleNamespace(is_authenticated=True, is_superuser=True)
        response = ResumenAsistenciasPacientesRehab.as_view()(request)
        summary.assert_called_with(fecha_desde=date(2026, 11, 5), fecha_hasta=date(2026, 11, 20))
        self.assertIn("resumen_asistencias_2026-11-05_2026-11-20.xlsx", response["Content-Disposition"])
        ns = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
        with ZipFile(BytesIO(response.content)) as archive:
            strings = ET.fromstring(archive.read("xl/sharedStrings.xml"))
            texts = ["".join(node.itertext()) for node in strings]
            sheet = ET.fromstring(archive.read("xl/worksheets/sheet1.xml"))
        cells = {cell.attrib["r"]: cell for cell in sheet.findall(".//s:c", ns)}
        self.assertEqual(texts[int(cells["A4"].find("s:v", ns).text)], "Lopez, Eva")
        self.assertEqual(float(cells["B4"].find("s:v", ns).text), 5)
        self.assertEqual(float(cells["D4"].find("s:v", ns).text), 0.8)
        self.assertEqual(texts[int(cells["D6"].find("s:v", ns).text)], "Sin horas teóricas")
        request = RequestFactory().get("/", dict(params, export="xlsx", fecha_hasta="invalid"))
        request.user = SimpleNamespace(is_authenticated=True, is_superuser=True)
        response = ResumenAsistenciasPacientesRehab.as_view()(request)
        self.assertNotIn("Content-Disposition", response)
