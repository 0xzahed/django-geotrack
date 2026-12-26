"""
Utilities to extract the real client IP address from a Django request.
Handles cases where the app is behind a reverse proxy / load balancer
(Nginx, Cloudflare, etc.) where REMOTE_ADDR would otherwise be the proxy's IP.
"""

import ipaddress
from typing import Optional


def parse_ip(value: Optional[str]) -> Optional[str]:
    """
    Returns the IP address in a header value, or None when it does not contain one.
    Accepts the "1.2.3.4:5678" and "[::1]:5678" forms that some proxies send.

    Clients can put any text in these headers, so nothing else may reach the
    database or the URL of a geolocation provider.
    """
    text = (value or "").strip()
    if text.startswith("["):
        text = text[1:].split("]")[0]
    elif text.count(":") == 1:
        text = text.split(":")[0]
    try:
        address = ipaddress.ip_address(text.split("%")[0])
    except ValueError:
        return None
    return str(getattr(address, "ipv4_mapped", None) or address)


def get_client_ip(request) -> Optional[str]:
    """
    Returns the best-guess real IP address of the client making the request.

    Priority order (a header without a valid IP address is skipped):
    1. CF-Connecting-IP (Cloudflare)
    2. X-Forwarded-For (first IP in the chain = original client)
    3. X-Real-IP (set by some Nginx configs)
    4. REMOTE_ADDR (direct connection, no proxy)

    A client can send these headers itself, so do not use the result for access control.
    """
    meta = request.META
    return (
        parse_ip(meta.get("HTTP_CF_CONNECTING_IP"))
        or parse_ip((meta.get("HTTP_X_FORWARDED_FOR") or "").split(",")[0])
        or parse_ip(meta.get("HTTP_X_REAL_IP"))
        or parse_ip(meta.get("REMOTE_ADDR"))
    )


def is_private_ip(ip: Optional[str]) -> bool:
    """
    Returns True if the IP is a local/private address (e.g. during local dev),
    where geolocation lookups will not return meaningful results.
    """
    try:
        return not ipaddress.ip_address(ip or "").is_global
    except ValueError:
        return True
