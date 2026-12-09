"""Small, local-only Locust workload for certification smoke measurements.

The workload never calls a paid model provider. Set YANI_LOCUST_EMAIL and
YANI_LOCUST_PASSWORD to exercise authenticated endpoints; otherwise the public
health check remains available for infrastructure smoke testing.
"""

import os

from locust import HttpUser, between, task


class YaniLocalUser(HttpUser):
    wait_time = between(0.2, 0.8)

    def on_start(self) -> None:
        email = os.getenv("YANI_LOCUST_EMAIL")
        password = os.getenv("YANI_LOCUST_PASSWORD")
        self.token: str | None = None
        if not email or not password:
            return
        with self.client.post(
            "/api/v1/auth/token",
            data={"username": email, "password": password},
            name="POST /auth/token",
            catch_response=True,
        ) as response:
            if response.ok:
                self.token = response.json().get("access_token")
            else:
                response.failure(f"login returned {response.status_code}")

    @task(5)
    def health(self) -> None:
        self.client.get("/api/v1/health", name="GET /health")

    @task(2)
    def operations_health(self) -> None:
        if not self.token:
            return
        self.client.get(
            "/api/v1/operations/health",
            headers={"Authorization": f"Bearer {self.token}"},
            name="GET /operations/health",
        )

    @task(1)
    def model_catalog(self) -> None:
        if not self.token:
            return
        self.client.get(
            "/api/v1/models",
            headers={"Authorization": f"Bearer {self.token}"},
            name="GET /models",
        )
