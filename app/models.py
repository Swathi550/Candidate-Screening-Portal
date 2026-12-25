import secrets
from datetime import datetime, timezone
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()
now = lambda: datetime.now(timezone.utc)

class Candidate(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    token = db.Column(db.String(40), unique=True, default=lambda: secrets.token_urlsafe(12))
    data = db.Column(db.JSON, default=dict)    # verified personal details
    state = db.Column(db.JSON)                 # progress, so a refresh resumes
    status = db.Column(db.String(20), default="not started")
    updated_at = db.Column(db.DateTime, default=now, onupdate=now)

class Question(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    phase = db.Column(db.String(10), default="interview")   # detail | interview
    key = db.Column(db.String(40), nullable=False)
    label = db.Column(db.String(80), nullable=False)
    prompt = db.Column(db.Text, nullable=False)
    rule = db.Column(db.String(20), default="text")
    min_words = db.Column(db.Integer, default=1)
    keywords = db.Column(db.Text, default="")
    followup = db.Column(db.Text, default="")
    position = db.Column(db.Integer, default=0)

class Setting(db.Model):
    key = db.Column(db.String(30), primary_key=True)
    value = db.Column(db.Text, nullable=False)

class Answer(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    candidate_id = db.Column(db.ForeignKey("candidate.id"), nullable=False)
    question = db.Column(db.Text, nullable=False)
    answer = db.Column(db.Text, nullable=False)
    verified = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=now)

class Log(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    candidate_id = db.Column(db.ForeignKey("candidate.id"), nullable=False)
    field = db.Column(db.String(80))
    action = db.Column(db.String(30))
    old = db.Column(db.Text)
    new = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=now)

DEFAULT_SETTINGS = {
    "company": "ALTOS Technologies",
    "assistant": "Anika",
    "greeting": "Hello! Welcome to ALTOS Technologies. I'm Anika, your virtual HR assistant.",
    "instructions": "I'll review your details and guide you through your interview one question at a time.",
    "closing": "Thank you for your time. Your verified details and interview responses have been saved.",
}

DETAILS = [("name", "Full name", "What is your full name?"), ("email", "Email", "What is your email address?"),
           ("phone", "Mobile number", "What is your 10-digit mobile number?"),
           ("address", "Address", "What is your full address, including PIN code?")]

def seed():
    if Setting.query.first():
        return
    db.session.add_all(Setting(key=k, value=v) for k, v in DEFAULT_SETTINGS.items())
    for i, (key, label, prompt) in enumerate(DETAILS):
        db.session.add(Question(phase="detail", key=key, label=label, prompt=prompt, rule=key, position=i))
    db.session.add_all([
        Question(key="intro", label="Introduction", prompt="Please tell me about yourself.", min_words=15, position=10,
                 followup="Could you add your education and what you have worked on?"),
        Question(key="skills", label="Skills", prompt="Which programming languages or tools do you use?", min_words=3, position=11,
                 keywords="python, java, javascript, c++, sql, flask, react, html", followup="Please name the specific languages or tools."),
        Question(key="experience_years", label="Years of experience", prompt="How many years of work experience do you have?",
                 rule="number", position=12),
    ])
    db.session.add(Candidate(token="demo", data={"name": "Rahul Kumar", "email": "hiii",
                                                  "phone": "98765432101", "address": "Kochi"}))
    db.session.commit()
