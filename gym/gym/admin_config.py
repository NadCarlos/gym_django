from django.contrib.admin.apps import AdminConfig


class CermedAdminConfig(AdminConfig):
    default_site = "gym.admin_site.CermedAdminSite"
