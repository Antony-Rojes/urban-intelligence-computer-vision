from fastapi.testclient import TestClient

from core.main import app

client = TestClient(app)


def test_health_check_reports_online():
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["status"] == "online"


def test_features_endpoint_returns_four_categories():
    response = client.get("/api/features")
    assert response.status_code == 200
    body = response.json()
    assert len(body["categories"]) == 4


def test_analyze_rejects_unknown_feature():
    response = client.post(
        "/api/analyze",
        json={"video_filename": "does_not_exist.mp4", "feature": "not_a_real_feature"},
    )
    assert response.status_code == 400


def test_analyze_rejects_missing_video():
    response = client.post(
        "/api/analyze",
        json={"video_filename": "does_not_exist.mp4", "feature": "pothole"},
    )
    assert response.status_code == 404


def test_job_not_found_returns_404():
    response = client.get("/api/jobs/not-a-real-job-id")
    assert response.status_code == 404
