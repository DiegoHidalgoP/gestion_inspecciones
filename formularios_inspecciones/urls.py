from django.urls import path

from . import views

app_name = "formularios_inspecciones"

urlpatterns = [
    path("", views.seleccionar_inspeccion, name="seleccionar"),
    path("ot/<int:id_ot>/equipo/<int:id_equipo>/", views.pauta_inspeccion, name="pauta"),
    path("polines/ot/<int:id_ot>/", views.polines_inspeccion, name="polines"),
]
