from django.contrib.auth import login
from django.conf import settings
from django.shortcuts import redirect, render
from django.views import View
from usuarios.forms import LoginForm
from utils.permissions import tiene_area, solo_areas
from utils.roles import COMBINACIONES_VALIDAS, AREAS


class LoginView(View):

    def get(self, request):
        return render(request, 'usuarios/login.html', {
            "form": LoginForm()
        })

    def post(self, request):
        form = LoginForm(request.POST or None)

        if form.is_valid():
            user = form.login(request)

            if not user:
                return render(request, 'usuarios/login.html', {"form": form})

            if settings.CERMED_INSTANCE == "verano":
                from gym.instance import VERANO_GROUPS

                if not (user.is_staff or user.is_superuser or tiene_area(user, *VERANO_GROUPS)):
                    form.add_error(None, "No tiene permisos para acceder a CERMED Verano")
                    return render(request, 'usuarios/login.html', {"form": form})
                login(request, user)
                ingreso_only = solo_areas(user, ["IngresoRehab"])
                return redirect("check_in_rehab" if ingreso_only and not (user.is_staff or user.is_superuser) else "inicio_rehab")

            if not tiene_area(
                user,
                AREAS["GIMNASIO"],
                AREAS["REHAB"],
                AREAS["FINANZAS"],
                AREAS["PROFESIONAL"],
                AREAS["INGRESOREHAB"],
            ):
                form.add_error(None, "No tiene permisos para acceder al sistema")
                return render(request, 'usuarios/login.html', {"form": form})

            login(request, user)

            if user.is_staff:
                return redirect("inicio_rehab")

            if solo_areas(user, COMBINACIONES_VALIDAS["IngresoRehab"]):
                return redirect("check_in_rehab")

            if solo_areas(user, COMBINACIONES_VALIDAS["gym"]):
                return redirect("inicio")

            if solo_areas(user, COMBINACIONES_VALIDAS["rehab"]) or solo_areas(user, COMBINACIONES_VALIDAS["profesional"]):
                return redirect("inicio_rehab")
            
            if (
                solo_areas(user, COMBINACIONES_VALIDAS["gym_rehab"])
                and tiene_area(user, AREAS["GIMNASIO"], AREAS["REHAB"])
            ):
                return redirect("inicio")

            if tiene_area(user, AREAS["FINANZAS"]):
                return redirect("index")

            form.add_error(None, "Configuración de permisos inválida")
        
        return render(request, 'usuarios/login.html', {"form": form})
