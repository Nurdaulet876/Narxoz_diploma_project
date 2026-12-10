"""Интеграционные тесты API: CRUD курсов, студенты, активность, заметки, администрирование."""

COURSE = {"code": "CCC-2014B", "title": "Базы данных", "lms": "Moodle", "term": "2026 осень"}


def test_course_crud(client, world):
    h = world["h_t1"]
    r = client.post("/api/courses", headers=h, json=COURSE)
    assert r.status_code == 201
    cid = r.json()["id"]
    assert client.post("/api/courses", headers=h, json=COURSE).status_code == 409
    r = client.put(f"/api/courses/{cid}", headers=h, json={**COURSE, "title": "Базы данных 2"})
    assert r.status_code == 200 and r.json()["title"] == "Базы данных 2"
    assert client.get(f"/api/courses/{cid}", headers=h).json()["stats"]["n"] == 0
    assert client.delete(f"/api/courses/{cid}", headers=h).status_code == 204
    assert client.get(f"/api/courses/{cid}", headers=h).status_code == 404


def test_course_validation(client, world):
    r = client.post("/api/courses", headers=world["h_t1"], json={"code": "x", "title": "", "lms": "Blackboard", "term": "?"})
    assert r.status_code == 422
    assert set(r.json()["error"]["details"]) == {"code", "title", "lms", "term"}


def test_admin_must_choose_teacher(client, world):
    h = world["h_admin"]
    assert client.post("/api/courses", headers=h, json=COURSE).status_code == 422
    r = client.post("/api/courses", headers=h, json={**COURSE, "teacher_id": world["t2"].id})
    assert r.status_code == 201 and r.json()["teacher_id"] == world["t2"].id


def test_search_filter_pagination(client, world):
    h = world["h_admin"]
    assert client.get("/api/courses?search=bbb", headers=h).json()["total"] == 1  # кириллица: lower() в SQLite только для ASCII, в PostgreSQL работает
    assert client.get("/api/courses?lms=Moodle", headers=h).json()["items"][0]["code"] == "AAA-2014J"
    page = client.get("/api/courses?size=1&page=2", headers=h).json()
    assert page["pages"] == 2 and page["page"] == 2 and len(page["items"]) == 1


def test_enroll_new_and_existing_student(client, world):
    h, cid = world["h_t1"], world["c1"].id
    assert client.post(f"/api/courses/{cid}/students", headers=h, json={"email": "new@x.kz"}).status_code == 422
    assert client.post(f"/api/courses/{cid}/students", headers=h, json={"email": "new@x.kz", "full_name": "Новый"}).status_code == 201
    assert client.post(f"/api/courses/{cid}/students", headers=h, json={"email": "s2@test.kz"}).status_code == 201
    assert client.post(f"/api/courses/{cid}/students", headers=h, json={"email": "s2@test.kz"}).status_code == 409
    assert client.post(f"/api/courses/{cid}/students", headers=h, json={"email": "t2@test.kz"}).status_code == 409
    rows = client.get(f"/api/courses/{cid}/students?search=нов", headers=h).json()["items"]
    assert len(rows) == 1 and rows[0]["risk_level"] == "none"


def test_activity_crud_and_duplicate_week(client, world):
    h, eid = world["h_t1"], world["e1"].id
    body = {"week": 7, "clicks": 40, "active_days": 3, "submitted": 1, "late": 0, "missed": 0, "score": 77}
    r = client.post(f"/api/enrollments/{eid}/activity", headers=h, json=body)
    assert r.status_code == 201
    aid = r.json()["id"]
    assert client.post(f"/api/enrollments/{eid}/activity", headers=h, json=body).status_code == 409
    assert client.put(f"/api/activity/{aid}", headers=h, json={**body, "clicks": 41}).json()["clicks"] == 41
    assert client.delete(f"/api/activity/{aid}", headers=h).status_code == 204
    detail = client.get(f"/api/enrollments/{eid}", headers=h).json()
    assert [a["week"] for a in detail["activities"]] == [1, 2, 3, 4, 5, 6]


def test_notes_crud_hidden_from_student(client, world):
    h, eid = world["h_t1"], world["e1"].id
    r = client.post(f"/api/enrollments/{eid}/notes", headers=h, json={"kind": "call", "status": "planned", "text": "Позвонить в пятницу"})
    assert r.status_code == 201
    nid = r.json()["id"]
    assert client.put(f"/api/notes/{nid}", headers=h, json={"kind": "call", "status": "done", "text": "Позвонил(а)"}).json()["status"] == "done"
    assert client.get(f"/api/enrollments/{eid}", headers=world["h_s1"]).json()["notes"] == []
    assert client.delete(f"/api/notes/{nid}", headers=h).status_code == 204


def test_admin_users_and_audit(client, world):
    h = world["h_admin"]
    r = client.post("/api/admin/users", headers=h, json={"full_name": "Преп Новый", "email": "t3@x.kz", "role": "teacher", "password": "abc12345"})
    assert r.status_code == 201
    uid = r.json()["id"]
    assert client.get("/api/admin/users?role=teacher", headers=h).json()["total"] == 3
    assert client.post(f"/api/admin/users/{uid}/toggle-active", headers=h).json()["is_active"] is False
    assert client.delete(f"/api/admin/users/{world['t1'].id}", headers=h).status_code == 409  # есть курсы
    assert client.delete(f"/api/admin/users/{uid}", headers=h).status_code == 204
    actions = [a["action"] for a in client.get("/api/admin/audit", headers=h).json()["items"]]
    assert "Удалён пользователь" in actions


def test_dashboards(client, world):
    d = client.get("/api/dashboard/teacher", headers=world["h_t1"]).json()
    assert d["total"] == 1 and d["model_ready"] is False
    a = client.get("/api/dashboard/admin", headers=world["h_admin"]).json()
    assert a["users"] == 5 and a["courses"] == 2
