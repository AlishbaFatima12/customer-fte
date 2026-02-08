"""Load tests with Locust.

T097: Simulate concurrent users across all channels.
Target: 100 concurrent users, <2s p95 response time per NFR-001.
"""

from locust import HttpUser, task, between
import random
import string


def random_email():
    """Generate random email for testing."""
    chars = "".join(random.choices(string.ascii_lowercase, k=8))
    return f"test_{chars}@example.com"


class WebFormUser(HttpUser):
    """Simulate web form submissions."""

    wait_time = between(1, 3)
    weight = 50  # 50% of traffic

    @task(3)
    def submit_ticket(self):
        """Submit a new support ticket."""
        self.client.post(
            "/api/support/submit",
            json={
                "email": random_email(),
                "name": "Load Test User",
                "subject": "Test ticket from load test",
                "message": "This is a load test message to verify system performance.",
                "category": "general",
            },
        )

    @task(1)
    def check_health(self):
        """Check API health."""
        self.client.get("/health")


class WhatsAppSimulator(HttpUser):
    """Simulate WhatsApp webhook calls."""

    wait_time = between(2, 5)
    weight = 30  # 30% of traffic

    @task
    def incoming_message(self):
        """Simulate incoming WhatsApp message."""
        self.client.post(
            "/api/webhooks/whatsapp",
            data={
                "From": f"whatsapp:+1555{random.randint(1000000, 9999999)}",
                "Body": "I need help with my account please",
                "MessageSid": f"SM{''.join(random.choices(string.ascii_uppercase + string.digits, k=32))}",
            },
            headers={"X-Twilio-Signature": "load_test_sig"},
        )


class GmailSimulator(HttpUser):
    """Simulate Gmail Pub/Sub notifications."""

    wait_time = between(3, 7)
    weight = 20  # 20% of traffic

    @task
    def pubsub_notification(self):
        """Simulate Gmail Pub/Sub notification."""
        import base64
        import json

        data = {
            "emailAddress": "support@cloudflow.io",
            "historyId": str(random.randint(10000, 99999)),
        }
        encoded = base64.b64encode(json.dumps(data).encode()).decode()

        self.client.post(
            "/api/webhooks/gmail",
            json={
                "message": {
                    "data": encoded,
                    "messageId": str(random.randint(100000, 999999)),
                },
                "subscription": "projects/test/subscriptions/gmail-push",
            },
        )


class MixedUser(HttpUser):
    """Mixed user simulating various operations."""

    wait_time = between(1, 2)

    @task(5)
    def submit_form(self):
        """Submit web form."""
        self.client.post(
            "/api/support/submit",
            json={
                "email": random_email(),
                "name": "Mixed User",
                "subject": "Mixed load test",
                "message": "Testing mixed workload.",
            },
        )

    @task(2)
    def health_check(self):
        """Health check."""
        self.client.get("/health")

    @task(1)
    def metrics(self):
        """Get metrics."""
        self.client.get("/metrics")
