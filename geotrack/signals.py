"""
Automatically records a LoginHistory row every time a user logs in,
using Django's built-in user_logged_in signal — no changes needed to
your existing login view.

Wire this up in apps.py (see AppConfig.ready()).
"""

import logging

from django.contrib.auth.signals import user_logged_in
from django.dispatch import receiver

from .models import LoginHistory
from .providers import get_provider
from .utils import get_client_ip, is_private_ip

logger = logging.getLogger(__name__)


@receiver(user_logged_in)
def track_login_location(sender, request, user, **kwargs):
    ip = get_client_ip(request)

    country = country_code = division = district = city = None
    latitude = longitude = None

    if ip and not is_private_ip(ip):
        try:
            provider = get_provider()
            result = provider.lookup(ip)
            country = result.country
            country_code = result.country_code
            division = result.division
            district = result.district
            city = result.city
            latitude = result.latitude
            longitude = result.longitude
        except Exception as exc:
            # Never let a geolocation failure break the login flow.
            logger.warning("Geolocation lookup failed during login for %s: %s", user, exc)
    else:
        logger.info("Skipping geolocation for private/local IP: %s", ip)

    LoginHistory.objects.create(
        user=user,
        ip_address=ip or "0.0.0.0",
        country=country,
        country_code=country_code,
        division=division,
        district=district,
        city=city,
        latitude=latitude,
        longitude=longitude,
        user_agent=request.META.get("HTTP_USER_AGENT", ""),
    )
