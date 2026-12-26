# geotrack — Django Login Location Tracking

Automatically records **country / division / city** for every user login,
based on their IP address. No frontend permission popup needed.

## 1. Install

```bash
# straight from git (the package is not on PyPI yet):
pip install "git+https://github.com/0xzahed/django-geotrack.git"

# or copy the geotrack/ folder into your Django project, then:
pip install requests djangorestframework

# only if you plan to use the maxmind provider:
pip install geoip2
```

## 2. Add to `settings.py`

```python
INSTALLED_APPS = [
    # ...
    "rest_framework",
    "geotrack",
]

# Choose a provider: "ip_api" (default, free, no key needed), "ipinfo", or "maxmind"
GEOTRACK_PROVIDER = "ip_api"

# Only needed if GEOTRACK_PROVIDER = "ipinfo"
# GEOTRACK_IPINFO_TOKEN = "your_token_here"

# Only needed if GEOTRACK_PROVIDER = "maxmind"
# GEOTRACK_MAXMIND_DB_PATH = "/path/to/GeoLite2-City.mmdb"
```

## 3. Add to `urls.py`

```python
urlpatterns = [
    # ...
    path("api/geotrack/", include("geotrack.urls")),
]
```

## 4. Migrate

Migrations ship with the package, so just:

```bash
python manage.py migrate
```

## That's it — how it works

`geotrack` listens to Django's built-in `user_logged_in` signal and saves a
`LoginHistory` row with the location. Logins that go through
`django.contrib.auth.login()` need no change: Django's own login views, the
admin, `django-allauth` and custom views that call `login()`.

If a lookup or the save fails, it is logged and the login goes on.

### Token logins (simplejwt)

`djangorestframework-simplejwt` does not call `login()`, so it does not send
the signal. Send it from the token serializer:

```python
from django.contrib.auth.signals import user_logged_in
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer


class TrackedTokenSerializer(TokenObtainPairSerializer):
    def validate(self, attrs):
        data = super().validate(attrs)
        user_logged_in.send(sender=self.user.__class__, request=self.context["request"], user=self.user)
        return data


# urls.py
path("api/token/", TokenObtainPairView.as_view(serializer_class=TrackedTokenSerializer))
```

If you set `UPDATE_LAST_LOGIN` in simplejwt, turn it off: Django updates
`last_login` itself when it gets this signal.

### Where the IP address comes from

`CF-Connecting-IP`, then the first address in `X-Forwarded-For`, then
`X-Real-IP`, then the connection itself. Values that are not an IP address are
skipped. A client can send these headers itself, so treat the history as
information, not as proof, unless your proxy overwrites them.

## API Endpoints

| Method | URL                                    | Description                          |
|--------|-----------------------------------------|---------------------------------------|
| GET    | `/api/geotrack/login-history/`          | Full login history (paginated by DRF)|
| GET    | `/api/geotrack/latest-location/`        | Just the most recent login location  |

Both require the user to be authenticated (uses DRF's `IsAuthenticated`).

## Viewing in Django Admin

Login history is also visible (read-only) in `/admin/` once you register the
app — already wired up in `admin.py`.

## Notes on accuracy

IP-based geolocation is **not GPS-accurate**. For Bangladesh specifically:
- `ip_api` (ip-api.com) generally gives good Division-level results (e.g. "Dhaka Division").
- Mobile network IPs (Grameenphone, Robi, Banglalink etc.) sometimes resolve to
  the ISP's gateway location rather than the user's exact city — this is a
  limitation of IP geolocation in general, not something fixable in code.
- If you need higher accuracy, you'd need to fall back to browser Geolocation
  API (GPS/WiFi-based) with a user permission prompt — this repo intentionally
  avoids that for a frictionless login flow, per your requirements.

## Switching providers later

Because lookups go through the `get_provider()` factory in `providers.py`,
switching from `ip_api` to `ipinfo` or `maxmind` is just a one-line settings
change (`GEOTRACK_PROVIDER = "..."`) — no other code changes needed.

## Development

```bash
pip install -e . djangorestframework-simplejwt
python -m django test --settings tests.settings --pythonpath .
```

See [CHANGELOG.md](CHANGELOG.md) for what changed.
