"""Тесты аутентификации и прав доступа."""
from tests.conftest import make_user, token


def test_register_login_me(client):
    r = client.post("/api/auth/register", json={"full_name": "Новый Студент", "email": "New@X.kz", "password": "abc12345"})
    assert r.status_code == 201
    assert r.json()["user"]["role"] == "student" and r.json()["user"]["email"] == "new@x.kz"
    h = token(client, "new@x.kz", "abc12345")
    assert client.get("/api/auth/me", headers=h).json()["full_name"] == "Новый Студент"


def test_register_duplicate_email_409(client, db):
    make_user(db, "dup@x.kz", "student")
    r = client.post("/api/auth/register", json={"full_name": "Дубль", "email": "dup@x.kz", "password": "abc12345"})
    assert r.status_code == 409 and r.json()["error"]["details"]["email"]


def test_register_validation_422_has_field_errors(client):
    r = client.post("/api/auth/register", json={"full_name": "A", "email": "bad", "password": "short"})
    assert r.status_code == 422
    assert set(r.json()["error"]["details"]) >= {"full_name", "email", "password"}


def test_login_wrong_password_401(client, db):
    make_user(db, "u@x.kz", "student")
    r = client.post("/api/auth/login", json={"email": "u@x.kz", "password": "nope1234"})
    assert r.status_code == 401 and r.json()["error"]["code"] == "UNAUTHORIZED"


def test_blocked_user_cannot_login_403(client, db):
    make_user(db, "b@x.kz", "teacher", active=False)
    assert client.post("/api/auth/login", json={"email": "b@x.kz", "password": "pass1234"}).status_code == 403


def test_protected_endpoint_requires_token(client):
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_password_is_stored_hashed(client, db):
    from app.models import User

    client.post("/api/auth/register", json={"full_name": "Хеш", "email": "h@x.kz", "password": "abc12345"})
    u = db.query(User).filter_by(email="h@x.kz").one()
    assert "abc12345" not in u.password_hash


def test_change_password(client, db):
    make_user(db, "c@x.kz", "student")
    h = token(client, "c@x.kz")
    assert client.post("/api/auth/me/password", headers=h, json={"old_password": "bad", "new_password": "newpass12"}).status_code == 400
    assert client.post("/api/auth/me/password", headers=h, json={"old_password": "pass1234", "new_password": "newpass12"}).status_code == 204
    token(client, "c@x.kz", "newpass12")


def test_role_permissions(client, world):
    w = world
    # студент не видит курсы и админку
    assert client.get("/api/courses", headers=w["h_s1"]).status_code == 403
    assert client.get("/api/admin/users", headers=w["h_t1"]).status_code == 403
    # преподаватель видит только свои курсы
    codes = [c["code"] for c in client.get("/api/courses", headers=w["h_t1"]).json()["items"]]
    assert codes == ["AAA-2014J"]
    assert client.get(f"/api/courses/{w['c2'].id}", headers=w["h_t1"]).status_code == 403
    # студент видит только свою карточку
    assert client.get(f"/api/enrollments/{w['e1'].id}", headers=w["h_s1"]).status_code == 200
    assert client.get(f"/api/enrollments/{w['e2'].id}", headers=w["h_s1"]).status_code == 403
    # и не может её менять
    assert client.post(f"/api/enrollments/{w['e1'].id}/activity", headers=w["h_s1"],
                       json={"week": 9, "clicks": 1, "active_days": 1}).status_code == 403
    # админ видит всё
    assert client.get("/api/courses", headers=w["h_admin"]).json()["total"] == 2


def test_admin_cannot_block_or_demote_self(client, world):
    w = world
    aid = w["admin"].id
    assert client.post(f"/api/admin/users/{aid}/toggle-active", headers=w["h_admin"]).status_code == 422
    r = client.put(f"/api/admin/users/{aid}", headers=w["h_admin"], json={"full_name": "Админ", "email": "admin@test.kz", "role": "teacher"})
    assert r.status_code == 422
