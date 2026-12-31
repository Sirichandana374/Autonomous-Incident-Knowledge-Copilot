"""Locust load test for API Gateway endpoints."""

from locust import HttpUser, between, task


class CopilotApiUser(HttpUser):
    wait_time = between(0.5, 2.0)

    @task(3)
    def health_check(self):
        self.client.get("/health")

    @task(2)
    def readiness_check(self):
        self.client.get("/ready")

    @task(1)
    def metrics_check(self):
        self.client.get("/metrics")
