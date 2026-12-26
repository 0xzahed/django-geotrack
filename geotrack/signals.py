"""
Automatically records a LoginHistory row every time a user logs in,
using Django's built-in user_logged_in signal — no changes needed to
your existing login view.

Wire this up in apps.py (see AppConfig.ready()).
"""

import logging

from django.contrib.auth.signals import user_logged_in
from django.db import router, transaction
from django.dispatch import receiver

from .models import LoginHistory
from .providers import GeoResult, get_provider
from .utils import get_client_ip, is_private_ip

logger = logging.getLogger(__name__)


LOCATION_FIELDS = ("country", "country_code", "division", "district", "city", "latitude", "longitude")


def _fit(field_name, value):
    """Shortens text that is too long for its column. PostgreSQL and MySQL reject it otherwise."""
    max_length = LoginHistory._meta.get_field(field_name).max_length
    return value[:max_length] if max_length and isinstance(value, str) else value


@receiver(user_logged_in)
def track_login_location(sender, request, user, **kwargs):
    # Never let tracking break the login flow.
    try:
        _record_login(request, user)
    except Exception:
        logger.exception("Login history could not be saved for user %s", user.pk)


def _record_login(request, user):
    ip = get_client_ip(request)
    result = GeoResult()

    if ip and not is_private_ip(ip):
        try:
            result = get_provider().lookup(ip)
        except Exception as exc:
            logger.warning("Geolocation lookup failed during login for user %s: %s", user.pk, exc)
    else:
        logger.info("Skipping geolocation for private/local IP: %s", ip)

    # The savepoint keeps a surrounding transaction (ATOMIC_REQUESTS) usable when the insert fails.
    with transaction.atomic(using=router.db_for_write(LoginHistory)):
        LoginHistory.objects.create(
            user=user,
            ip_address=ip or "0.0.0.0",
            user_agent=request.META.get("HTTP_USER_AGENT", "").replace("\x00", ""),
            **{name: _fit(name, getattr(result, name)) for name in LOCATION_FIELDS},
        )
