from django.urls import path

from . import views

app_name = "creador_soma"

urlpatterns = [
    path("ot/<int:id_ot>/equipo/<int:id_equipo>/pauta.pptx",
         views.descargar_pauta, {"formato": "pptx"}, name="descargar_pptx"),
    path("ot/<int:id_ot>/equipo/<int:id_equipo>/pauta.pdf",
         views.descargar_pauta, {"formato": "pdf"}, name="descargar_pdf"),
]
