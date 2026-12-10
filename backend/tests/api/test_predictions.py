"""Интеграционные тесты: импорт CSV, работа без модели и с моделью, прогнозы, «что если»."""

HEADER = "email,name,week,clicks,active_days,forum_clicks,quiz_clicks,submitted,late,missed,score"


def upload(client, h, cid, text, name="export.csv"):
    return client.post(f"/api/courses/{cid}/import", headers=h, files={"file": (name, text.encode("utf-8"), "text/csv")})


def test_without_model_site_works_but_says_not_ready(client, world):
    h, cid = world["h_t1"], world["c1"].id
    r = upload(client, h, cid, HEADER + "\ns1@test.kz,,7,60,4,3,9,0,0,0,")
    assert r.status_code == 200 and r.json()["model_ready"] is False and r.json()["predictions_updated"] == 0
    r = client.post(f"/api/courses/{cid}/recalculate", headers=h)
    assert r.status_code == 503 and r.json()["error"]["code"] == "MODEL_NOT_READY"
    detail = client.get(f"/api/enrollments/{world['e1'].id}", headers=h).json()
    assert detail["prediction"] is None and detail["model_ready"] is False
    assert client.get("/api/admin/model", headers=world["h_admin"]).json()["ready"] is False


def test_import_creates_students_and_reports_errors(client, world, db):
    h, cid = world["h_t1"], world["c1"].id
    text = "\n".join([HEADER, "s1@test.kz,,7,60,4,3,9,1,0,0,90", "new@x.kz,Новый Студент,1,20,2,0,1,0,0,1,",
                      "bad-email,X,1,1,9,0,0,0,0,0,", "t2@test.kz,Преп,1,1,1,0,0,0,0,0,"])
    r = upload(client, h, cid, text).json()
    assert r["rows_ok"] == 2 and r["rows_failed"] == 2 and r["students_created"] == 1
    assert client.get(f"/api/courses/{cid}/students", headers=h).json()["total"] == 2
    jobs = client.get("/api/admin/imports", headers=world["h_admin"]).json()
    assert jobs[0]["status"] == "partial" and jobs[0]["rows_failed"] == 2


def test_import_rejects_bad_file(client, world):
    r = upload(client, world["h_t1"], world["c1"].id, "a,b\n1,2")
    assert r.status_code == 422 and "Не хватает колонок" in r.json()["error"]["details"]["file"]


def test_predictions_with_trained_model(client, world, trained_model):
    w = world
    h = w["h_t1"]
    assert client.get("/api/admin/model", headers=w["h_admin"]).json()["ready"] is True
    r = client.post("/api/admin/model/reload", headers=w["h_admin"])
    assert r.status_code == 200 and r.json()["predictions_updated"] == 2

    good = client.get(f"/api/enrollments/{w['e1'].id}", headers=h).json()
    weak = client.get(f"/api/enrollments/{w['e2'].id}", headers=w["h_t2"]).json()
    assert good["prediction"]["probability"] < weak["prediction"]["probability"]
    assert weak["prediction"]["risk_level"] == "high"
    assert weak["prediction"]["factors"], "объяснение прогноза должно быть"
    assert weak["prediction"]["model_version"] == "test-v1"

    # переход в высокий риск создаёт уведомление преподавателю курса
    notes = client.get("/api/notifications", headers=w["h_t2"]).json()
    assert any("высокого риска" in n["text"] for n in notes)

    # «что если»: больше активности и сданные задания снижают риск
    sim = client.post(f"/api/enrollments/{w['e2'].id}/what-if", headers=w["h_s2"],
                      json={"extra_clicks": 80, "submit_missed": 3, "score_boost": 0, "back_to_study": True}).json()
    assert sim["simulated"] < sim["current"]

    # правка активности пересчитывает прогноз
    before = len(good["history"])
    client.post(f"/api/enrollments/{w['e1'].id}/activity", headers=h, json={"week": 7, "clicks": 0, "active_days": 0, "missed": 1})
    after = client.get(f"/api/enrollments/{w['e1'].id}", headers=h).json()
    assert len(after["history"]) == before + 1

    # пересчёт курса и экспорт
    assert client.post(f"/api/courses/{w['c1'].id}/recalculate", headers=h).json()["updated"] == 1
    csv = client.get(f"/api/courses/{w['c1'].id}/export", headers=h).text
    assert csv.splitlines()[0].startswith("student,email,risk_probability")

    # версия модели в истории
    versions = client.get("/api/admin/model", headers=w["h_admin"]).json()["versions"]
    assert versions[0]["version"] == "test-v1" and versions[0]["is_active"]


def test_student_sees_own_prediction(client, world, trained_model):
    client.post("/api/admin/model/reload", headers=world["h_admin"])
    mine = client.get("/api/me/courses", headers=world["h_s1"]).json()
    assert len(mine) == 1 and mine[0]["prediction"]["risk_level"] in {"low", "medium", "high"}


def test_model_with_wrong_features_is_rejected(client, world, trained_model):
    import json

    meta_path = trained_model / "model_meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    meta["feature_names"] = ["clicks_only"]
    meta_path.write_text(json.dumps(meta), encoding="utf-8")
    from app.ml.predictor import reset_cache

    reset_cache()
    r = client.post("/api/admin/model/reload", headers=world["h_admin"])
    assert r.status_code == 503
