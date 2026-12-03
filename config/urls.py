from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("inspecciones/", include("formularios_inspecciones.urls")),
    path("sap/", include("data_sap.urls")),
    path("soma/", include("creador_soma.urls")),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
