"""Instance boundaries apply even to superusers and direct URL requests."""

from django.conf import settings
from django.http import Http404
from django.shortcuts import redirect
from django.utils.deprecation import MiddlewareMixin
from django.views.static import serve


VERANO_GROUPS = ("Rehabilitacion", "Profesional", "IngresoRehab")


def instance_context(request):
    return {
        "CERMED_VERANO": settings.CERMED_INSTANCE == "verano",
        "CERMED_NAME": "CERMED Verano"
        if settings.CERMED_INSTANCE == "verano"
        else "CERMED",
    }


class InstanceBoundaryMiddleware(MiddlewareMixin):
    def process_view(self, request, view_func, view_args, view_kwargs):
        if settings.CERMED_INSTANCE != "verano":
            return None
        if settings.DEBUG and view_func is serve:
            return None

        from administracion import urls as admin_urls
        from rehabilitacion import urls as rehab_urls

        match = request.resolver_match
        name = match.url_name
        if match.namespace == "admin":
            from gym.admin_site import VERANO_ADMIN_MODELS

            model_admin = getattr(view_func, "model_admin", None)
            if model_admin is not None:
                if model_admin.model._meta.label_lower in VERANO_ADMIN_MODELS:
                    return None
            elif name in {
                "index",
                "login",
                "logout",
                "password_change",
                "password_change_done",
                "jsi18n",
            }:
                return None
            elif name == "app_list" and view_kwargs.get("app_label") in {
                "auth",
                "administracion",
                "rehabilitacion",
            }:
                return None
            raise Http404("Este modelo no está disponible en CERMED Verano")
        if name == "inicio" and match.route == "":
            return redirect("inicio_rehab")

        # Enumerate the existing route groups: new modules are closed by default.
        rehab_routes = (
            rehab_urls.inicio
            + rehab_urls.pacientes
            + rehab_urls.profesionales
            + rehab_urls.rehabilitacion
            + rehab_urls.alta
            + rehab_urls.tipos_discapacidad
            + rehab_urls.diagnosticos_etiologicos
            + rehab_urls.diagnosticos_funcionales
            + rehab_urls.tratamiento_profesional
            + rehab_urls.agenda
            + rehab_urls.asistencia
            + rehab_urls.informes
        )
        if match.route.startswith("rehabilitacion/"):
            if name in {route.name for route in rehab_routes}:
                return None
        elif match.route.startswith("administracion/"):
            catalog_routes = (
                admin_urls.obra_social
                + admin_urls.prestaciones
                + admin_urls.tratamientos
            )
            allowed = {route.name for route in catalog_routes} | {
                "pacientes_csv",
                "profesional_csv",
                "paciente_reactivate",
                "error_profesional_existente",
                "error_paciente_existente",
                "tratamientos_por_profesional",
                "profesionales_por_tratamiento",
            }
            if name in allowed and view_kwargs.get("area", 2) == 2:
                return None
        elif match.route.startswith("usuarios/") and name in {
            "login",
            "logout",
            "register",
        }:
            return None
        elif name == "error" and match.route == "error/":
            return None
        raise Http404("Esta función no está disponible en CERMED Verano")
