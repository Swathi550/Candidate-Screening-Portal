import pytest
from app import create_app
from app.models import db, Candidate, Answer, Log

@pytest.fixture
def app(tmp_path):
    app = create_app({"TESTING": True, "SECRET_KEY": "t", "ADMIN_PASSWORD": "pw",
                      "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 't.db'}"})
    yield app

def say(client, text):
    return client.post("/api/demo/answer", json={"answer": text}).get_json()

def test_full_interview(app):
    c = app.test_client()
    view = c.post("/api/demo/start").get_json()
    assert view["label"] == "Email"                        # correct name is skipped
    assert say(c, "bad")["label"] == "Email"
    assert say(c, "rahul@gmail.com")["confirm"]
    with app.app_context():
        assert Candidate.query.one().data["email"] == "hiii"   # unchanged until confirmed
    say(c, "yes")
    assert "digits" in say(c, "98765")["say"]
    say(c, "+91 81234 56789")
    say(c, "yes")
    say(c, "Kochi")
    say(c, "12 MG Road, Kochi, Kerala 682016")
    assert say(c, "yes")["label"] == "Introduction"
    assert say(c, "I am Rahul")["label"] == "Introduction"   # follow-up
    say(c, "I studied computer science in Kochi and built two web projects using Flask last year")
    say(c, "Python, SQL and Flask")
    assert say(c, "2")["done"]
    with app.app_context():
        assert Candidate.query.one().data["phone"] == "8123456789"
        assert Answer.query.count() == 3 and Log.query.filter_by(action="corrected").count() == 3

def test_admin_needs_password_and_csrf(app):
    c = app.test_client()
    assert c.get("/admin").status_code == 302
    assert c.post("/admin/login", data={"password": "pw"}).status_code == 400
    c.get("/admin/login")
    with c.session_transaction() as s:
        token = s["csrf"]
    c.post("/admin/login", data={"password": "pw", "csrf": token})
    c.post("/admin/question", data={"csrf": token, "label": "Notice", "prompt": "What is your notice period?"})
    assert b"notice period" in c.get("/admin").data

def test_bad_input(app):
    c = app.test_client()
    assert c.post("/api/nobody/start").status_code == 404
    assert c.post("/api/demo/answer", json={"answer": " "}).status_code == 400
    assert c.post("/api/tts", json={"text": " "}).status_code == 400

def test_verify_page_shows_initial_details(app):
    c = app.test_client()
    res = c.get("/verify/demo")
    assert res.status_code == 200
    assert b"Rahul Kumar" in res.data
    assert b"Begin Interview" in res.data
