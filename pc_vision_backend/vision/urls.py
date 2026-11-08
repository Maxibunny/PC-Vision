from django.urls import path
from .views import health, methods_catalog, process_image

urlpatterns = [
    path("health/", health),
    path("methods/", methods_catalog),
    path("process-image/", process_image),
]
