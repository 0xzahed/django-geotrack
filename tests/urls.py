from django.contrib import admin
from django.contrib.auth.views import LoginView
from django.urls import include, path
from rest_framework_simplejwt.views import TokenObtainPairView

from .tokens import TrackedTokenSerializer

urlpatterns = [
    path("admin/", admin.site.urls),
    path("login/", LoginView.as_view(template_name="admin/login.html", next_page="/")),
    path("token/", TokenObtainPairView.as_view(serializer_class=TrackedTokenSerializer)),
    path("api/geotrack/", include("geotrack.urls")),
]
