from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from galeria import views as galeria_views

urlpatterns = [
    path("", galeria_views.home, name="home"),
    path("admin/", admin.site.urls),
    path("galeria/", include("galeria.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
