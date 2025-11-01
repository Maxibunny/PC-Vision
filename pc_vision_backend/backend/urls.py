from django.http import HttpResponse
from django.contrib import admin
from django.urls import path, include

def home(request):
    return HttpResponse("<h1>✅ Django работает!<br>API доступен по /api/process-image/</h1>")

urlpatterns = [
    path('', home),
    path('admin/', admin.site.urls),
    path('api/', include('vision.urls')),
]
