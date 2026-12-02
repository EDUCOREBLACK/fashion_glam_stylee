"""Tests del seguimiento de pedidos."""

from django.conf import settings
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse


class TrackingRateLimitTests(TestCase):
    """El seguimiento limita los POST por IP para evitar enumeración."""

    def setUp(self):
        cache.clear()
        self.url = reverse("tracking:track")
        self.ip = "203.0.113.30"
        self.limit = int(settings.RATELIMIT_TRACKING.split("/")[0])
        self.data = {"tracking_code": "NOEXISTE", "contact": "x@example.com"}

    def test_tracking_blocks_after_limit(self):
        for _ in range(self.limit):
            response = self.client.post(self.url, self.data, REMOTE_ADDR=self.ip)
            self.assertEqual(response.status_code, 200)

        response = self.client.post(self.url, self.data, REMOTE_ADDR=self.ip)

        self.assertEqual(response.status_code, 429)
        self.assertContains(response, "Demasiadas consultas", status_code=429)

    def test_uses_x_real_ip_header(self):
        """Detrás de nginx, la IP real llega en X-Real-IP.

        Peticiones desde la misma IP de nginx (REMOTE_ADDR) pero con distinto
        X-Real-IP deben contar en cubos separados.
        """
        for _ in range(self.limit):
            response = self.client.post(
                self.url,
                self.data,
                REMOTE_ADDR="172.19.0.4",
                HTTP_X_REAL_IP=self.ip,
            )
            self.assertEqual(response.status_code, 200)

        blocked = self.client.post(
            self.url, self.data, REMOTE_ADDR="172.19.0.4", HTTP_X_REAL_IP=self.ip
        )
        self.assertEqual(blocked.status_code, 429)

        other = self.client.post(
            self.url,
            self.data,
            REMOTE_ADDR="172.19.0.4",
            HTTP_X_REAL_IP="203.0.113.31",
        )
        self.assertEqual(other.status_code, 200)
