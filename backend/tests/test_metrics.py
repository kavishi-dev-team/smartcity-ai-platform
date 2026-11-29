from fastapi.testclient import TestClient

from app.main import app


def test_prometheus_metrics_endpoint_exposes_http_and_domain_metrics():
    client = TestClient(app)

    health_res = client.get("/health")
    assert health_res.status_code == 200

    metrics_res = client.get("/metrics")
    assert metrics_res.status_code == 200
    assert "text/plain" in metrics_res.headers.get("content-type", "")

    body = metrics_res.text
    assert "smartcity_app_info" in body
    assert 'smartcity_http_requests_total{handler="/health",method="GET",status="200"}' in body
    assert "smartcity_http_request_duration_seconds_bucket" in body
    assert "smartcity_db_up" in body
