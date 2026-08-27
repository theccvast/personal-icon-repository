"""A-001 冒烟测试：App Factory 可构建且 /api/health 可用。"""


def test_health_ok(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}
