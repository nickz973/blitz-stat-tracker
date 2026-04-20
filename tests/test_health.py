import unittest

try:
    from fastapi.testclient import TestClient

    from app.main import app
except ModuleNotFoundError:
    TestClient = None
    app = None


@unittest.skipIf(TestClient is None, "FastAPI test client dependencies are not installed")
class HealthRouteTests(unittest.TestCase):
    def test_health_check(self) -> None:
        client = TestClient(app)

        response = client.get("/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")


if __name__ == "__main__":
    unittest.main()
