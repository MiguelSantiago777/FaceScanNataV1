from django.urls import path

from . import views

app_name = "galeria"

urlpatterns = [
    path("evento/<slug:evento_slug>/", views.galeria_evento, name="galeria_evento"),
    path("evento/<slug:evento_slug>/buscar-selfie/", views.buscar_por_selfie, name="buscar_por_selfie"),
]
