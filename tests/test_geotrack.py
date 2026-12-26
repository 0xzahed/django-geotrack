from unittest import mock

import requests
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import DatabaseError
from django.test import RequestFactory, SimpleTestCase, TestCase
from rest_framework.test import APIClient

from geotrack.models import LoginHistory
from geotrack.providers import GeoResult, IPAPIProvider
from geotrack.utils import get_client_ip, is_private_ip

DHAKA = GeoResult(country="Bangladesh", country_code="BD", division="Dhaka Division", city="Dhaka", latitude=23.8, longitude=90.4)
PUBLIC = "103.4.145.2"


class ClientIpTests(SimpleTestCase):
    def ip(self, **meta):
        return get_client_ip(RequestFactory().get("/", **meta))

    def test_order_of_headers(self):
        self.assertEqual(self.ip(REMOTE_ADDR="9.9.9.9"), "9.9.9.9")
        self.assertEqual(self.ip(HTTP_X_REAL_IP="8.8.4.4"), "8.8.4.4")
        self.assertEqual(self.ip(HTTP_X_FORWARDED_FOR=f"{PUBLIC}, 10.0.0.1", HTTP_X_REAL_IP="8.8.4.4"), PUBLIC)
        self.assertEqual(self.ip(HTTP_CF_CONNECTING_IP="1.1.1.1", HTTP_X_FORWARDED_FOR=PUBLIC), "1.1.1.1")

    def test_values_that_are_not_an_address_are_skipped(self):
        for bad in ("unknown", "", "<script>", "1.2.3", "8.8.8.8/../../x?y=1", "a" * 500):
            with self.subTest(bad):
                self.assertEqual(self.ip(HTTP_X_FORWARDED_FOR=bad, REMOTE_ADDR="9.9.9.9"), "9.9.9.9")
                self.assertEqual(self.ip(HTTP_CF_CONNECTING_IP=bad, HTTP_X_FORWARDED_FOR=PUBLIC), PUBLIC)
        self.assertIsNone(self.ip(REMOTE_ADDR=""))

    def test_ports_and_ipv6(self):
        self.assertEqual(self.ip(HTTP_X_FORWARDED_FOR=f"{PUBLIC}:51234"), PUBLIC)
        self.assertEqual(self.ip(HTTP_X_FORWARDED_FOR="[2001:4860:4860::8888]:443"), "2001:4860:4860::8888")
        self.assertEqual(self.ip(HTTP_X_FORWARDED_FOR="2001:4860:4860::8888"), "2001:4860:4860::8888")
        self.assertEqual(self.ip(HTTP_X_FORWARDED_FOR=f"::ffff:{PUBLIC}"), PUBLIC)

    def test_private_addresses(self):
        for ip in ("127.0.0.1", "10.1.2.3", "192.168.0.1", "172.20.0.1", "169.254.1.1", "100.64.0.1", "::1", "fd00::1", "fe80::1", "", None, "x"):
            self.assertTrue(is_private_ip(ip), ip)
        for ip in (PUBLIC, "172.32.0.1", "8.8.8.8", "2001:4860:4860::8888"):
            self.assertFalse(is_private_ip(ip), ip)


class ProviderTests(SimpleTestCase):
    def test_failures_give_an_empty_result(self):
        with mock.patch("geotrack.providers.requests.get", side_effect=requests.ConnectionError):
            self.assertTrue(IPAPIProvider().lookup(PUBLIC).is_empty())


class LoginTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user("rahim", password="pw-for-tests")

    def login(self, **headers):
        return self.client.post("/login/", {"username": "rahim", "password": "pw-for-tests"}, **headers)

    def lookup(self, **kwargs):
        return mock.patch.object(IPAPIProvider, "lookup", **(kwargs or {"return_value": DHAKA}))

    def test_a_login_is_recorded(self):
        with self.lookup() as lookup:
            self.assertEqual(self.login(HTTP_X_FORWARDED_FOR=PUBLIC, HTTP_USER_AGENT="Test").status_code, 302)
        lookup.assert_called_once_with(PUBLIC)
        row = LoginHistory.objects.get()
        self.assertEqual((row.user, row.ip_address, row.city, row.user_agent), (self.user, PUBLIC, "Dhaka", "Test"))

    def test_a_local_login_is_not_looked_up(self):
        with self.lookup() as lookup:
            self.login()
        lookup.assert_not_called()
        self.assertIsNone(LoginHistory.objects.get().city)

    def test_a_bad_header_is_never_sent_to_the_provider_or_stored(self):
        with self.lookup() as lookup:
            self.assertEqual(self.login(HTTP_X_FORWARDED_FOR="8.8.8.8/../x").status_code, 302)
        lookup.assert_not_called()
        self.assertEqual(LoginHistory.objects.get().ip_address, "127.0.0.1")

    def test_a_failed_lookup_does_not_stop_the_login(self):
        with self.lookup(side_effect=RuntimeError("down")):
            self.assertEqual(self.login(HTTP_X_FORWARDED_FOR=PUBLIC).status_code, 302)
        self.assertEqual(LoginHistory.objects.get().ip_address, PUBLIC)

    def test_a_failed_save_does_not_stop_the_login(self):
        with self.lookup(), mock.patch.object(LoginHistory, "save", side_effect=DatabaseError("no table")):
            self.assertEqual(self.login(HTTP_X_FORWARDED_FOR=PUBLIC).status_code, 302)
        self.assertTrue(get_user_model().objects.exists())  # the surrounding transaction still works

    def test_long_names_are_shortened(self):
        with self.lookup(return_value=GeoResult(country="Bangladesh", city="x" * 300)):
            self.login(HTTP_X_FORWARDED_FOR=PUBLIC)
        self.assertEqual(len(LoginHistory.objects.get().city), 100)

    def test_simplejwt_login_with_the_serializer_from_the_readme(self):
        with self.lookup():
            r = self.client.post("/token/", {"username": "rahim", "password": "pw-for-tests"}, HTTP_X_FORWARDED_FOR=PUBLIC)
        self.assertEqual(r.status_code, 200)
        self.assertIn("access", r.json())
        self.assertEqual(LoginHistory.objects.get().city, "Dhaka")


class ApiTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user("rahim")
        self.other = User.objects.create_user("karim")
        self.api = APIClient()

    def test_login_is_required(self):
        for url in ("/api/geotrack/login-history/", "/api/geotrack/latest-location/"):
            self.assertEqual(self.api.get(url).status_code, 403)

    def test_only_the_own_history(self):
        LoginHistory.objects.create(user=self.user, ip_address="1.1.1.1", city="Dhaka")
        LoginHistory.objects.create(user=self.user, ip_address="1.1.1.2", city="Khulna")
        LoginHistory.objects.create(user=self.other, ip_address="8.8.8.8", city="Sylhet")
        self.api.force_authenticate(self.user)
        self.assertEqual([r["city"] for r in self.api.get("/api/geotrack/login-history/").json()], ["Khulna", "Dhaka"])
        self.assertEqual(self.api.get("/api/geotrack/latest-location/").json()["city"], "Khulna")

    def test_no_history_yet(self):
        self.api.force_authenticate(self.user)
        self.assertEqual(self.api.get("/api/geotrack/latest-location/").status_code, 404)

    def test_migrations_match_the_models(self):
        call_command("makemigrations", "geotrack", check=True, dry_run=True, verbosity=0)

    def test_admin_page(self):
        admin = get_user_model().objects.create_superuser("boss", password="pw-for-tests")
        LoginHistory.objects.create(user=self.user, ip_address="1.1.1.1", city="Dhaka")
        self.client.force_login(admin)
        self.assertContains(self.client.get("/admin/geotrack/loginhistory/"), "Dhaka")
