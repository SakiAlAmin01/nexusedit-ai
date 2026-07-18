"""
API performance benchmark.

Run with:
    locust -f benchmarks/locustfile.py --host http://localhost:8000

Then open http://localhost:8089 to configure user count/spawn rate and
start the run. Locust reports RPS, response time percentiles, and error
rate live, and can export a CSV report (`--csv=report`) for
Performance Benchmarking records.

Per the Performance Benchmarking standard, this covers the API surface that
exists today (health checks, auth flows). Extend `NexusEditUser`'s task set
as each phase adds endpoints — an image-upload task belongs here starting
Phase 3, a batch-submission task starting Phase 4, etc.
"""

import uuid

from locust import HttpUser, between, task


class NexusEditUser(HttpUser):
    """Simulates a client exercising the currently-implemented API surface."""

    wait_time = between(1, 3)

    def on_start(self) -> None:
        """Registers and logs in a fresh user for this simulated client."""
        email = f"loadtest-{uuid.uuid4().hex[:12]}@example.com"
        password = "a-strong-load-test-password"

        self.client.post(
            "/api/v1/auth/register",
            json={"email": email, "password": password, "full_name": "Load Test"},
        )
        response = self.client.post(
            "/api/v1/auth/login", json={"email": email, "password": password}
        )
        body = response.json()
        self.access_token = body.get("data", {}).get("access_token")

    @task(5)
    def liveness(self) -> None:
        """Weighted heavily: liveness should stay fast under any load."""
        self.client.get("/api/v1/health/live")

    @task(2)
    def readiness(self) -> None:
        self.client.get("/api/v1/health/ready")

    @task(3)
    def get_profile(self) -> None:
        if not getattr(self, "access_token", None):
            return
        self.client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {self.access_token}"},
        )
