# Changelog

## 0.1.1 - 2026-12-26

Fixed

- A login no longer fails when `X-Forwarded-For` or a similar header holds something that is not an IP address, when a location name is too long, or when the history row cannot be saved.
- Header values that are not an IP address are never sent to the geolocation provider. The next header is used instead.
- Addresses with a port (`1.2.3.4:5678`, `[::1]:5678`) and IPv4 addresses inside IPv6 (`::ffff:1.2.3.4`) are read correctly.
- All private and reserved ranges are skipped, including link-local, carrier-grade NAT and private IPv6.
- README: `simplejwt` token logins are not tracked by themselves. It now shows how to track them.

Added

- Tests and CI for Django 4.2, 5.2 and 6.0.

## 0.1.0

- First release.
