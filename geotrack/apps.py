from django.apps import AppConfig


class GeotrackConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "geotrack"

    def ready(self):
        import geotrack.signals  # noqa: F401  (registers the login signal)
