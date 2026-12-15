"""4강 실습 05 · Task API 테스트 (CI에서 push · PR 때마다 실행)

로컬 실행:  pytest -v
"""


def test_health(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["ok"] is True


def test_list_tasks(client):
    res = client.get("/api/tasks")
    assert res.status_code == 200
    assert [t["title"] for t in res.json()] == ["요구사항 정리", "API 설계"]


def test_create_task(client):
    res = client.post("/api/tasks", json={"title": "로그인 화면", "assignee": "u2"})
    assert res.status_code == 201
    task = res.json()
    assert task["status"] == "todo"
    assert task["progress"] == 0
    # 목록에도 보여야 한다
    assert len(client.get("/api/tasks").json()) == 3


def test_create_task_requires_title(client):
    # title 이 비어 있으면 입력값 오류
    res = client.post("/api/tasks", json={"title": ""})
    assert res.status_code == 422


def test_complete_task(client):
    res = client.patch("/api/tasks/t1", json={"status": "done"})
    assert res.status_code == 200
    assert res.json()["progress"] == 1
    # 상태로 거르기
    done = client.get("/api/tasks", params={"status": "done"}).json()
    assert [t["id"] for t in done] == ["t1"]


def test_reopen_task_resets_progress(client):
    client.patch("/api/tasks/t1", json={"status": "done"})
    res = client.patch("/api/tasks/t1", json={"status": "doing"})
    assert res.json()["progress"] == 0


def test_update_unknown_task(client):
    res = client.patch("/api/tasks/nope", json={"status": "done"})
    assert res.status_code == 404
