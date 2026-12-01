from datetime import date, time
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth.models import Group, Permission, User
from django.contrib.contenttypes.models import ContentType
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection, IntegrityError
from django.test import Client, TestCase, TransactionTestCase, override_settings
from django.urls import reverse

from administracion.models import (
    Area,
    Dia,
    Localidad,
    Pais,
    Provincia,
    Sexo,
    Paciente,
    PacienteArea,
    Profesional,
    ProfesionalArea,
    ProfesionalTratamiento,
    Tratamiento,
)
from rehabilitacion.models import (
    AgendaRehab,
    Archivo,
    AsistenciaRehab,
    AsistenciaRehabTeorica,
    Conocer,
    Derivador,
    DisponibilidadProfesionalRehab,
    EstadoCertificado,
    Informe,
    Link,
    PacienteRehabilitacion,
    Situacion,
    TipoInforme,
    Turno,
)
from rehabilitacion.services.verano_copy import build_snapshot, import_snapshot


def source_data():
    rehab_group = Group.objects.create(name="Rehabilitacion")
    Group.objects.create(name="IngresoRehab")
    Group.objects.create(name="Profesional")
    finance = Group.objects.create(name="Finanzas")
    permission = Permission.objects.get(
        codename="view_paciente", content_type__app_label="administracion"
    )
    rehab_group.permissions.add(permission)
    user = User.objects.create_user("rehab", password="test-password")
    user.groups.add(rehab_group, finance)
    user.user_permissions.add(permission)
    author = User.objects.create_user(
        "autor-administracion", password="author-password"
    )
    author.groups.add(finance)
    admin = User.objects.create_superuser(
        "admin", "admin@example.test", "admin-password"
    )
    rehab_area = Area.objects.create(pk=2, nombre="Rehabilitacion")
    other_area = Area.objects.create(pk=3, nombre="Fisiatria")
    pais = Pais.objects.create(nombre="Argentina")
    provincia = Provincia.objects.create(nombre="Cordoba", pais=pais)
    localidad = Localidad.objects.create(nombre="Rio Cuarto", provincia=provincia)
    sexo = Sexo.objects.create(nombre="Masculino")
    patient = Paciente.objects.create(
        nombre="Ana",
        apellido="Perez",
        numero_dni="12345678",
        fecha_nacimiento=date(1990, 1, 1),
        id_usuario=author,
    )
    inactive = Paciente.objects.create(
        nombre="Inactivo",
        apellido="Perez",
        numero_dni="22345678",
        fecha_nacimiento=date(1990, 1, 1),
        id_usuario=author,
        activo=False,
    )
    excluded = Paciente.objects.create(
        nombre="Solo Fisiatria",
        apellido="Perez",
        numero_dni="32345678",
        fecha_nacimiento=date(1990, 1, 1),
        id_usuario=author,
    )
    patient_area = PacienteArea.objects.create(
        id_paciente=patient, id_area=rehab_area, id_usuario=author
    )
    PacienteArea.objects.create(
        id_paciente=inactive, id_area=rehab_area, id_usuario=author, activo=False
    )
    PacienteArea.objects.create(
        id_paciente=patient, id_area=other_area, id_usuario=author
    )
    PacienteArea.objects.create(
        id_paciente=excluded, id_area=other_area, id_usuario=author
    )
    professional = Profesional.objects.create(
        nombre="Luis",
        apellido="Perez",
        numero_dni="87654321",
        matricula="MP1",
        fecha_nacimiento=date(1980, 1, 1),
        id_usuario=author,
        id_localidad=localidad,
        id_sexo=sexo,
    )
    professional_area = ProfesionalArea.objects.create(
        id_profesional=professional,
        id_area=rehab_area,
        id_usuario=user,
    )
    treatment = Tratamiento.objects.create(nombre="Kinesiologia")
    assignment = ProfesionalTratamiento.objects.create(
        id_profesional=professional,
        id_tratamiento=treatment,
        fecha_inicio=date(2026, 1, 1),
    )
    conocer = Conocer.objects.create(pk=1, nombre="Redes")
    PacienteRehabilitacion.objects.create(
        id_paciente_area=patient_area,
        id_estado_certificado=EstadoCertificado.objects.create(nombre="SI"),
        id_derivador=Derivador.objects.create(nombre="Derivador", id_usuario=author),
        id_conocer=conocer,
        id_usuario=user,
    )
    Situacion.objects.get_or_create(pk=1, defaults={"nombre": "Carga inicial"})
    agenda = AgendaRehab.objects.create(
        fecha=date(2026, 1, 1),
        hora_inicio=time(9),
        hora_fin=time(10),
        id_dia=Dia.objects.create(pk=1, nombre="Lunes"),
        id_tratamiento_rehab=treatment,
        id_paciente_area=patient_area,
        id_profesional_area=professional_area,
        tiempo=1,
        id_usuario=user,
    )
    DisponibilidadProfesionalRehab.objects.create(
        id_profesional_area=professional_area,
        id_dia=agenda.id_dia,
        hora_inicio=time(8),
        hora_fin=time(12),
        fecha_inicio=date(2026, 1, 1),
        id_usuario=user,
    )
    AsistenciaRehab.objects.create(id_agenda_rehab=agenda)
    AsistenciaRehabTeorica.objects.create(id_agenda_rehab=agenda)
    report = Informe.objects.create(
        fecha=date(2026, 1, 1),
        id_profesional=professional,
        id_profesional_tratamiento=assignment,
        id_tipo_informe=TipoInforme.objects.create(nombre="Evolucion"),
        id_paciente=patient,
    )
    Archivo.objects.create(id_informe=report, archivo="informes_rehab/no-copiar.pdf")
    Link.objects.create(
        id_informe=report, nombre="No copiar", url="https://example.test/informe"
    )
    Turno.objects.create(
        paciente_id=excluded,
        profesional_id=professional,
        tratamiento_id=treatment,
        fecha=date(2026, 1, 1),
        hora=time(10),
    )
    return user, admin


class VeranoCopyTests(TransactionTestCase):
    def setUp(self):
        self.user, self.admin = source_data()

    def import_into_empty_target(self, snapshot):
        call_command("flush", interactive=False, verbosity=0)
        # Real migrations create this seed, even in an otherwise empty database.
        Situacion.objects.create(pk=1, nombre="Carga inicial")
        with override_settings(CERMED_INSTANCE="verano"), patch.dict(
            connection.settings_dict, NAME="cermed_verano"
        ):
            return import_snapshot(snapshot)

    def test_selective_copy_preserves_agendas_users_permissions_and_excludes_history(
        self,
    ):
        original_password = self.user.password
        original_timestamp = AgendaRehab.objects.get().momento_de_carga
        snapshot = build_snapshot()
        author = User.objects.get(username="autor-administracion")
        self.assertTrue(author.is_active)  # Export never changes the source.
        self.assertTrue(author.check_password("author-password"))
        self.import_into_empty_target(snapshot)
        self.assertEqual(
            set(Paciente.objects.values_list("numero_dni", flat=True)),
            {"12345678", "22345678"},
        )
        self.assertFalse(Paciente.objects.get(numero_dni="22345678").activo)
        self.assertEqual(
            set(PacienteArea.objects.values_list("id_area_id", flat=True)), {2}
        )
        self.assertEqual(AgendaRehab.objects.count(), 1)
        self.assertEqual(AgendaRehab.objects.get().momento_de_carga, original_timestamp)
        self.assertEqual(DisponibilidadProfesionalRehab.objects.count(), 1)
        for model in (
            Informe,
            Archivo,
            Link,
            AsistenciaRehab,
            AsistenciaRehabTeorica,
            Turno,
        ):
            self.assertEqual(model.objects.count(), 0)
        copied_user = User.objects.get(username="rehab")
        self.assertEqual(copied_user.password, original_password)
        self.assertTrue(copied_user.has_perm("administracion.view_paciente"))
        self.assertEqual(
            set(copied_user.groups.values_list("name", flat=True)),
            {"Rehabilitacion", "Finanzas"},
        )
        author = User.objects.get(username="autor-administracion")
        self.assertFalse(author.is_active)
        self.assertFalse(author.has_usable_password())
        self.assertFalse(author.groups.exists())
        self.assertEqual(
            Paciente.objects.get(numero_dni="12345678").id_usuario_id, author.pk
        )

    def test_import_preserves_legacy_group_and_custom_user_permissions(self):
        legacy_type = ContentType.objects.create(
            app_label="rehabilitacion", model="diagnostico"
        )
        legacy_permission = Permission.objects.create(
            content_type=legacy_type,
            codename="add_diagnostico",
            name="Can add diagnostico",
        )
        Group.objects.get(name="Rehabilitacion").permissions.add(legacy_permission)
        custom_permission = Permission.objects.create(
            content_type=ContentType.objects.get_for_model(Paciente),
            codename="exportar_ficha_especial",
            name="Exportar ficha especial",
        )
        self.user.user_permissions.add(custom_permission)
        snapshot = build_snapshot()
        self.import_into_empty_target(snapshot)
        user = User.objects.get(username="rehab")
        self.assertTrue(user.has_perm("rehabilitacion.add_diagnostico"))
        self.assertTrue(user.has_perm("administracion.exportar_ficha_especial"))
        self.assertTrue(user.has_perm("administracion.view_paciente"))
        self.assertIsNone(
            ContentType.objects.get_by_natural_key(
                "rehabilitacion", "diagnostico"
            ).model_class()
        )

    def test_import_refuses_principal_and_nonempty_target(self):
        snapshot = build_snapshot()
        with self.assertRaisesMessage(CommandError, "solo puede ejecutarse"):
            import_snapshot(snapshot)
        with override_settings(CERMED_INSTANCE="verano"), patch.dict(
            connection.settings_dict, NAME="cermed_verano"
        ):
            with self.assertRaisesMessage(CommandError, "Destino no vacío"):
                import_snapshot(snapshot)
        self.assertEqual(Paciente.objects.count(), 3)

    def test_repeated_import_is_rejected(self):
        snapshot = build_snapshot()
        self.import_into_empty_target(snapshot)
        with override_settings(CERMED_INSTANCE="verano"), patch.dict(
            connection.settings_dict, NAME="cermed_verano"
        ):
            with self.assertRaisesMessage(CommandError, "Destino no vacío"):
                import_snapshot(snapshot)
        self.assertEqual(AgendaRehab.objects.count(), 1)

    def test_forbidden_models_are_rejected(self):
        snapshot = build_snapshot()
        snapshot["records"].append(
            {"model": "rehabilitacion.informe", "pk": 500, "fields": {}}
        )
        with override_settings(CERMED_INSTANCE="verano"), patch.dict(
            connection.settings_dict, NAME="cermed_verano"
        ):
            with self.assertRaisesMessage(CommandError, "no permitidos"):
                import_snapshot(snapshot)

    def test_broken_foreign_key_rolls_back_entire_import(self):
        snapshot = build_snapshot()
        group_record = next(
            r for r in snapshot["records"] if r["model"] == "auth.group"
        )
        group_record["fields"]["permissions"].append(
            [
                "add_diagnostico",
                "rehabilitacion",
                "diagnostico",
            ]
        )
        snapshot["records"] = [
            r for r in snapshot["records"] if r["model"] != "administracion.dia"
        ]
        with self.assertRaises(IntegrityError):
            self.import_into_empty_target(snapshot)
        self.assertEqual(Paciente.objects.count(), 0)
        self.assertEqual(User.objects.count(), 0)
        self.assertEqual(Situacion.objects.get(pk=1).nombre, "Carga inicial")
        self.assertFalse(
            ContentType.objects.filter(
                app_label="rehabilitacion", model="diagnostico"
            ).exists()
        )

    def test_export_writes_private_file_and_never_overwrites(self):
        with TemporaryDirectory() as directory:
            output = Path(directory) / "copia.json"
            call_command("verano_data", "export", str(output), stdout=StringIO())
            self.assertEqual(output.stat().st_mode & 0o777, 0o600)
            self.assertEqual(
                json.loads(output.read_text())["format"], "cermed-verano-v1"
            )
            with self.assertRaises(CommandError):
                call_command("verano_data", "export", str(output), stdout=StringIO())


@override_settings(CERMED_INSTANCE="verano")
class VeranoAccessTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user, cls.admin = source_data()

    def test_excluded_modules_are_blocked_even_for_superuser(self):
        self.client.force_login(self.admin)
        for name, args in (
            ("pacientes_fisiatria_list", [True]),
            ("turnos_rehab", []),
            ("pacientes_list", [True]),
            ("index", []),
            ("check_in", []),
            ("obras_sociales", [1]),
            ("pacientes_csv", [True, 3]),
            ("paciente_reactivate", [1, 3]),
            ("admin:rehabilitacion_turno_changelist", []),
            ("admin:administracion_pago_changelist", []),
        ):
            with self.subTest(name=name, args=args):
                for method in (self.client.get, self.client.post):
                    self.assertEqual(method(reverse(name, args=args)).status_code, 404)

    def test_admin_shows_users_and_rehab_but_hides_excluded_models(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("admin:index"))
        self.assertContains(response, "Administración de CERMED Verano")
        self.assertContains(response, reverse("admin:auth_user_changelist"))
        self.assertContains(
            response, reverse("admin:rehabilitacion_agendarehab_changelist")
        )
        self.assertNotContains(
            response, reverse("admin:rehabilitacion_turno_changelist")
        )
        self.assertNotContains(
            response, reverse("admin:administracion_pago_changelist")
        )
        self.assertEqual(
            self.client.get(reverse("admin:auth_user_changelist")).status_code, 200
        )
        self.assertEqual(
            self.client.get(reverse("admin:auth_group_changelist")).status_code, 200
        )

    def test_admin_requires_staff_access(self):
        self.assertEqual(self.client.get(reverse("admin:index")).status_code, 302)
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse("admin:index")).status_code, 302)

    @override_settings(CERMED_INSTANCE="principal")
    def test_principal_admin_keeps_its_models(self):
        self.client.force_login(self.admin)
        self.assertEqual(
            self.client.get(
                reverse("admin:administracion_pago_changelist")
            ).status_code,
            200,
        )

    def test_rehab_home_hides_excluded_modules_and_preserves_new_reports(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("inicio_rehab"))
        self.assertContains(response, "CERMED")
        self.assertContains(response, "Verano")
        self.assertContains(response, "css/verano.css")
        self.assertNotContains(response, "Fisiatria")
        self.assertNotContains(response, reverse("turnos_rehab"))
        self.assertNotContains(response, 'href="' + reverse("index") + '"')
        self.assertEqual(
            self.client.get(
                reverse("informes", args=[Paciente.objects.first().pk])
            ).status_code,
            200,
        )

    def test_exports_and_shared_catalogs_remain_available(self):
        self.client.force_login(self.user)
        for name, args in (
            ("pacientes_csv", [True, 2]),
            ("profesional_csv", [2]),
            ("obras_sociales", [2]),
            ("tratamientos", [2]),
        ):
            with self.subTest(name=name):
                self.assertEqual(
                    self.client.get(reverse(name, args=args)).status_code, 200
                )

    def test_multirole_login_goes_to_rehab_and_ingreso_to_checkin(self):
        response = self.client.post(
            reverse("login"), {"username": "rehab", "password": "test-password"}
        )
        self.assertRedirects(
            response, reverse("inicio_rehab"), fetch_redirect_response=False
        )
        self.client.logout()
        ingreso = User.objects.create_user("ingreso", password="test-password")
        ingreso.groups.add(Group.objects.get(name="IngresoRehab"))
        response = self.client.post(
            reverse("login"), {"username": "ingreso", "password": "test-password"}
        )
        self.assertRedirects(
            response, reverse("check_in_rehab"), fetch_redirect_response=False
        )
        self.assertContains(self.client.get(reverse("check_in_rehab")), "Verano")

    def test_ajax_dependencies_for_agendas_and_new_reports_are_available(self):
        self.client.force_login(self.user)
        professional = Profesional.objects.get()
        assignment = ProfesionalTratamiento.objects.get()
        response = self.client.get(
            reverse("tratamientos_por_profesional", args=[professional.pk])
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()[0]["id"], assignment.pk)
        response = self.client.get(
            reverse(
                "profesionales_por_tratamiento", args=[assignment.id_tratamiento_id]
            )
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()[0]["id"], professional.pk)

    def test_new_report_can_be_created(self):
        self.client.force_login(self.user)
        report = Informe.objects.get()
        response = self.client.post(
            reverse("informe_create", args=[report.id_paciente_id]),
            {
                "fecha": "2026-12-01",
                "id_paciente": report.id_paciente_id,
                "id_profesional": report.id_profesional_id,
                "id_profesional_tratamiento": report.id_profesional_tratamiento_id,
                "id_tipo_informe": report.id_tipo_informe_id,
                "observaciones": "Informe nuevo de Verano",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            Informe.objects.filter(observaciones="Informe nuevo de Verano").exists()
        )

    def test_checkin_creates_attendance_from_copied_agenda(self):
        ingreso = User.objects.create_user("checkin", password="test-password")
        ingreso.groups.add(Group.objects.get(name="IngresoRehab"))
        self.client.force_login(ingreso)
        AsistenciaRehab.objects.all().delete()
        with patch("rehabilitacion.views.asistencia.date") as clock:
            clock.today.return_value = date(2026, 11, 30)  # Monday
            response = self.client.post(
                reverse("check_in_rehab"), {"numero_dni": "12345678"}
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            AsistenciaRehab.objects.get().id_agenda_rehab_id,
            AgendaRehab.objects.get().pk,
        )

    def test_professional_deactivation_requires_post_and_csrf(self):
        self.client.force_login(self.user)
        professional = Profesional.objects.first()
        url = reverse("profesional_rehab_delete", args=[professional.pk])
        self.assertEqual(self.client.get(url).status_code, 405)
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.user)
        self.assertEqual(csrf_client.post(url).status_code, 403)
        self.assertRedirects(
            self.client.post(url),
            reverse("profesional_rehab_list"),
            fetch_redirect_response=False,
        )
        professional.refresh_from_db()
        self.assertFalse(professional.activo)

    @override_settings(CERMED_INSTANCE="principal")
    def test_principal_keeps_fisiatria_and_original_theme(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("inicio_rehab"))
        self.assertContains(response, "Fisiatria")
        self.assertNotContains(response, "css/verano.css")
