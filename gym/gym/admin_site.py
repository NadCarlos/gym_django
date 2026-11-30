from django.conf import settings
from django.contrib.admin import AdminSite
from django.urls import reverse

from rehabilitacion.services.verano_copy import COPY_MODELS


VERANO_ADMIN_MODELS = (COPY_MODELS - {"administracion.area"}) | {
    "rehabilitacion.informe",
    "rehabilitacion.archivo",
    "rehabilitacion.link",
    "rehabilitacion.asistenciarehab",
    "rehabilitacion.asistenciarehabteorica",
}


class CermedAdminSite(AdminSite):
    def get_app_list(self, request, app_label=None):
        app_list = super().get_app_list(request, app_label)
        if settings.CERMED_INSTANCE != "verano":
            return app_list
        for app in app_list:
            app["models"] = [
                model
                for model in app["models"]
                if model["model"]._meta.label_lower in VERANO_ADMIN_MODELS
            ]
        return [app for app in app_list if app["models"]]

    def each_context(self, request):
        context = super().each_context(request)
        if settings.CERMED_INSTANCE == "verano":
            context.update(
                site_header="Administración de CERMED Verano",
                site_title="CERMED Verano",
                site_url=reverse("inicio_rehab"),
            )
        return context
