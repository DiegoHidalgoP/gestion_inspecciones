from django.urls import path

from . import views

app_name = "data_sap"

urlpatterns = [
    path("ordenes/cargar/", views.cargar_ordenes, name="cargar_ordenes"),
]
