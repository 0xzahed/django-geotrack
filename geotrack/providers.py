"""
Pluggable IP geolocation providers.

Add a new provider by subclassing BaseGeoProvider and implementing lookup().
Switch providers in settings.py via GEOTRACK_PROVIDER = "ip_api" | "ipinfo" | "maxmind"
without changing any other code.
"""

import logging
from dataclasses import dataclass
from typing import Optional

import requests

logger = logging.getLogger(__name__)


@dataclass
class GeoResult:
    country: Optional[str] = None
    country_code: Optional[str] = None
    division: Optional[str] = None   # state / region / division (e.g. "Dhaka Division")
    district: Optional[str] = None   # city-adjacent admin unit, if provider gives it
    city: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    raw: Optional[dict] = None       # full raw response, kept for debugging/audit

    def is_empty(self) -> bool:
        return not any([self.country, self.division, self.city])


class BaseGeoProvider:
    """Base interface every geolocation provider must implement."""

    def lookup(self, ip: str) -> GeoResult:
        raise NotImplementedError


class IPAPIProvider(BaseGeoProvider):
    """
    Free provider: http://ip-api.com
    Rate limit: 45 requests/minute on the free tier (non-commercial use).
    Docs: https://ip-api.com/docs/api:json
    """

    URL = "http://ip-api.com/json/{ip}"
    FIELDS = "status,message,country,countryCode,regionName,city,lat,lon,query"

    def lookup(self, ip: str) -> GeoResult:
        try:
            resp = requests.get(
                self.URL.format(ip=ip),
                params={"fields": self.FIELDS},
                timeout=3,
            )
            data = resp.json()
        except (requests.RequestException, ValueError) as exc:
            logger.warning("IPAPIProvider lookup failed for %s: %s", ip, exc)
            return GeoResult()

        if data.get("status") != "success":
            logger.info("IPAPIProvider returned no data for %s: %s", ip, data.get("message"))
            return GeoResult(raw=data)

        return GeoResult(
            country=data.get("country"),
            country_code=data.get("countryCode"),
            division=data.get("regionName"),  # e.g. "Dhaka Division" for Bangladesh
            city=data.get("city"),
            latitude=data.get("lat"),
            longitude=data.get("lon"),
            raw=data,
        )


class IPInfoProvider(BaseGeoProvider):
    """
    Free tier provider: https://ipinfo.io (50k requests/month free).
    Requires an access token — set GEOTRACK_IPINFO_TOKEN in settings.
    Docs: https://ipinfo.io/developers
    """

    URL = "https://ipinfo.io/{ip}/json"

    def __init__(self, token: Optional[str] = None):
        self.token = token

    def lookup(self, ip: str) -> GeoResult:
        params = {"token": self.token} if self.token else {}
        try:
            resp = requests.get(self.URL.format(ip=ip), params=params, timeout=3)
            data = resp.json()
        except (requests.RequestException, ValueError) as exc:
            logger.warning("IPInfoProvider lookup failed for %s: %s", ip, exc)
            return GeoResult()

        if "bogon" in data or data.get("error"):
            return GeoResult(raw=data)

        lat, lon = None, None
        loc = data.get("loc")  # "lat,lon" string
        if loc and "," in loc:
            try:
                lat_str, lon_str = loc.split(",")
                lat, lon = float(lat_str), float(lon_str)
            except ValueError:
                pass

        return GeoResult(
            country=data.get("country"),   # ipinfo gives ISO code, e.g. "BD"
            country_code=data.get("country"),
            division=data.get("region"),   # e.g. "Dhaka Division"
            city=data.get("city"),
            latitude=lat,
            longitude=lon,
            raw=data,
        )


class MaxMindProvider(BaseGeoProvider):
    """
    Local MaxMind GeoLite2/GeoIP2 database lookup — no external API call, fastest option.
    Requires: pip install geoip2
    And a downloaded .mmdb file (GeoLite2-City.mmdb), path set via
    GEOTRACK_MAXMIND_DB_PATH in settings.

    Note: MaxMind's free GeoLite2 database is city-level for most of the world,
    but does NOT reliably return Bangladesh's Division names as a separate field —
    it usually only gives "subdivision" (roughly = division) and city.
    """

    def __init__(self, db_path: str):
        try:
            import geoip2.database  # imported lazily so the package isn't a hard dependency
        except ImportError as exc:
            raise ImportError(
                "MaxMindProvider requires the 'geoip2' package: pip install geoip2"
            ) from exc
        self._reader = geoip2.database.Reader(db_path)

    def lookup(self, ip: str) -> GeoResult:
        try:
            response = self._reader.city(ip)
        except Exception as exc:  # geoip2.errors.AddressNotFoundError, etc.
            logger.info("MaxMindProvider lookup failed for %s: %s", ip, exc)
            return GeoResult()

        division = None
        if response.subdivisions and response.subdivisions.most_specific.name:
            division = response.subdivisions.most_specific.name

        return GeoResult(
            country=response.country.name,
            country_code=response.country.iso_code,
            division=division,
            city=response.city.name,
            latitude=response.location.latitude,
            longitude=response.location.longitude,
        )


def get_provider() -> BaseGeoProvider:
    """
    Factory: reads GEOTRACK_PROVIDER from Django settings and returns the
    configured provider instance. Defaults to ip-api.com (no config needed).
    """
    from django.conf import settings

    provider_name = getattr(settings, "GEOTRACK_PROVIDER", "ip_api")

    if provider_name == "ip_api":
        return IPAPIProvider()
    elif provider_name == "ipinfo":
        token = getattr(settings, "GEOTRACK_IPINFO_TOKEN", None)
        return IPInfoProvider(token=token)
    elif provider_name == "maxmind":
        db_path = getattr(settings, "GEOTRACK_MAXMIND_DB_PATH", None)
        if not db_path:
            raise ValueError("GEOTRACK_MAXMIND_DB_PATH must be set to use the maxmind provider")
        return MaxMindProvider(db_path=db_path)
    else:
        raise ValueError(f"Unknown GEOTRACK_PROVIDER: {provider_name}")
