"""
Utilities to extract the real client IP address from a Django request.
Handles cases where the app is behind a reverse proxy / load balancer
(Nginx, Cloudflare, etc.) where REMOTE_ADDR would otherwise be the proxy's IP.
"""


def get_client_ip(request):
    """
    Returns the best-guess real IP address of the client making the request.

    Priority order:
    1. CF-Connecting-IP (Cloudflare)
    2. X-Forwarded-For (first IP in the chain = original client)
    3. X-Real-IP (set by some Nginx configs)
    4. REMOTE_ADDR (direct connection, no proxy)
    """
    cf_ip = request.META.get("HTTP_CF_CONNECTING_IP")
    if cf_ip:
        return cf_ip.strip()

    x_forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
    if x_forwarded_for:
        # X-Forwarded-For can be a comma-separated list: "client, proxy1, proxy2"
        # The first entry is the original client IP.
        return x_forwarded_for.split(",")[0].strip()

    x_real_ip = request.META.get("HTTP_X_REAL_IP")
    if x_real_ip:
        return x_real_ip.strip()

    return request.META.get("REMOTE_ADDR")


def is_private_ip(ip: str) -> bool:
    """
    Returns True if the IP is a local/private address (e.g. during local dev),
    where geolocation lookups will not return meaningful results.
    """
    if not ip:
        return True
    private_prefixes = ("127.", "10.", "192.168.", "::1", "localhost")
    if ip.startswith(private_prefixes):
        return True
    # 172.16.0.0 - 172.31.255.255
    if ip.startswith("172."):
        try:
            second_octet = int(ip.split(".")[1])
            if 16 <= second_octet <= 31:
                return True
        except (IndexError, ValueError):
            pass
    return False
