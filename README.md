# geotrack — Django Login Location Tracking

Automatically records **country / division / city** for every user login,
based on their IP address. No frontend permission popup needed.

## 1. Install

```bash
# from PyPI (once published):
pip install django-geotrack

# or straight from git:
pip install "git+https://github.com/<you>/geo-project.git#subdirectory=django_app"

# or copy the geotrack/ folder into your Django project, then:
pip install requests djangorestframework

# only if you plan to use the maxmind provider:
pip install "django-geotrack[maxmind]"   # (or: pip install geoip2)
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

`geotrack` hooks into Django's built-in `user_logged_in` signal. This means
**you do not need to change your existing login view at all** — whether
you're using Django's default auth, `django-rest-framework-simplejwt`,
`django-allauth`, or a custom login view that calls `django.contrib.auth.login()`,
this signal fires automatically and a `LoginHistory` row gets created with
the resolved location.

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
