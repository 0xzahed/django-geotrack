from django.urls import path

from .views import MyLatestLoginLocationView, MyLoginHistoryView

app_name = "geotrack"

urlpatterns = [
    path("login-history/", MyLoginHistoryView.as_view(), name="login-history"),
    path("latest-location/", MyLatestLoginLocationView.as_view(), name="latest-location"),
]
