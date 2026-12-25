import csv, hmac, io, os, re, secrets, subprocess, tempfile
from functools import wraps
from flask import Blueprint, Response, abort, current_app, flash, jsonify, redirect, render_template, request, session, url_for
from . import engine
from .models import db, Candidate, Question, Setting, Answer, Log, DEFAULT_SETTINGS
from .validators import RULES, check

web = Blueprint("web", __name__)

def _is_ephemeral_db():
    return bool(os.getenv("VERCEL") and not os.getenv("DATABASE_URL"))

def _save_ephemeral(c):
    if not _is_ephemeral_db():
        return
    tokens = list(session.get("ephemeral_tokens") or [])
    if c.token not in tokens:
        tokens.append(c.token)
        session["ephemeral_tokens"] = tokens[-10:]
    session[f"cand_{c.token}"] = {"data": c.data or {}, "state": c.state, "status": c.status}
    session.modified = True

def candidate_or_404(token):
    c = Candidate.query.filter_by(token=token).first()
    if c:
        return c
    if _is_ephemeral_db() and token in (session.get("ephemeral_tokens") or []):
        snap = session.get(f"cand_{token}") or {}
        c = Candidate(token=token, data=snap.get("data", {}), state=snap.get("state"),
                      status=snap.get("status", "not started"))
        db.session.add(c)
        db.session.commit()
        return c
    abort(404)

def csrf():
    session.setdefault("csrf", secrets.token_hex(16))
    return session["csrf"]

web.app_context_processor(lambda: {"csrf": csrf})

@web.before_request
def protect_forms():
    if request.method == "POST" and not request.path.startswith("/api/"):
        if not hmac.compare_digest(request.form.get("csrf", ""), csrf()):
            abort(400)

@web.route("/", methods=["GET", "POST"])
def home():
    if request.method == "POST":
        code = request.form.get("code", "").strip()
        if not code:                                       # new candidate, empty record
            c = Candidate(data={})
            db.session.add(c)
            db.session.commit()
            _save_ephemeral(c)
            code = c.token
        elif not Candidate.query.filter_by(token=code).first():
            flash("That access code was not found. Check it and try again.")
            return redirect(url_for(".home"))
        return redirect(url_for(".verify", token=code))
    return render_template("home.html", s=engine.settings())

@web.get("/verify/<token>")
def verify(token):
    c = candidate_or_404(token)
    initial_details = []
    for q in engine.questions("detail"):
        val = (c.data or {}).get(q.key, "")
        status, _ = check(val, q)
        initial_details.append({"label": q.label, "value": val, "state": "ok" if status == "ok" else "pending"})
    return render_template("verify.html", s=engine.settings(), token=token, candidate=c, initial_details=initial_details)

@web.post("/api/tts")
def local_tts():
    if os.name != "nt":
        return jsonify(error="Local SAPI TTS is only available on Windows."), 501
    text = (request.get_json(silent=True) or {}).get("text", "")
    if not isinstance(text, str) or not text.strip() or len(text) > 1200:
        return jsonify(error="Invalid text."), 400
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
            tmp_path = tf.name
        ps_script = (
            "$ErrorActionPreference = 'Stop'; "
            "Add-Type -AssemblyName System.Speech; "
            "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            "try { $s.SelectVoiceByHints([System.Speech.Synthesis.VoiceGender]::Female) } catch {}; "
            "$s.Rate = 0; "
            "$s.SetOutputToWaveFile($env:TTS_OUT); "
            "$s.Speak($env:TTS_TEXT); "
            "$s.SetOutputToNull(); "
            "$s.Dispose()"
        )
        env = {**os.environ, "TTS_OUT": tmp_path, "TTS_TEXT": text.strip()}
        subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_script],
            env=env, check=True, timeout=8,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        with open(tmp_path, "rb") as f:
            wav_bytes = f.read()
        if not wav_bytes:
            return jsonify(error="Empty TTS audio."), 500
        return Response(wav_bytes, mimetype="audio/wav")
    except Exception:
        return jsonify(error="TTS synthesis failed."), 500
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass

@web.post("/api/<token>/start")
def start(token):
    c = candidate_or_404(token)
    view = engine.start(c)
    _save_ephemeral(c)
    return jsonify(view)

@web.post("/api/<token>/answer")
def answer(token):
    c = candidate_or_404(token)
    reply = (request.get_json(silent=True) or {}).get("answer")
    if not isinstance(reply, str) or not reply.strip() or len(reply) > 2000:
        return jsonify(error="Please enter an answer (up to 2000 characters)."), 400
    view = engine.answer(c, reply)
    _save_ephemeral(c)
    return jsonify(view)

def admin_only(view):
    @wraps(view)
    def wrapped(*a, **k):
        return view(*a, **k) if session.get("admin") else redirect(url_for(".login"))
    return wrapped

@web.route("/admin/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        if hmac.compare_digest(request.form.get("password", "").encode(), current_app.config["ADMIN_PASSWORD"].encode()):
            session["admin"] = True
            return redirect(url_for(".admin"))
        flash("Wrong password.")
    return render_template("home.html", s=engine.settings(), login=True)

@web.get("/admin/logout")
def logout():
    session.pop("admin", None)
    return redirect(url_for(".login"))

@web.get("/admin")
@admin_only
def admin():
    return render_template("admin.html", s=engine.settings(), questions=engine.questions(), rules=list(RULES),
                           candidates=Candidate.query.order_by(Candidate.id.desc()).all(),
                           answers=Answer.query.order_by(Answer.id.desc()).all(),
                           logs=Log.query.order_by(Log.id.desc()).limit(200).all())

@web.post("/admin/settings")
@admin_only
def save_settings():
    for key in DEFAULT_SETTINGS:
        value = request.form.get(key, "").strip()
        if value:
            db.session.get(Setting, key).value = value
    db.session.commit()
    flash("Script saved.")
    return redirect(url_for(".admin"))

@web.post("/admin/question")
@admin_only
def save_question():
    f = request.form
    q = db.session.get(Question, f.get("id", type=int) or 0)
    if f.get("action") == "delete" and q:
        db.session.delete(q)
    else:
        label, prompt = f.get("label", "").strip(), f.get("prompt", "").strip()
        if not label or not prompt:
            flash("A question needs a label and the words to say.")
            return redirect(url_for(".admin"))
        if not q:
            q = Question(key=re.sub(r"\W+", "_", label.lower())[:40], phase=f.get("phase", "interview"))
            db.session.add(q)
        q.label, q.prompt, q.rule = label, prompt, f.get("rule") if f.get("rule") in RULES else "text"
        q.min_words, q.position = f.get("min_words", 1, type=int), f.get("position", 0, type=int)
        q.keywords, q.followup = f.get("keywords", "").strip(), f.get("followup", "").strip()
    db.session.commit()
    flash("Questions updated. Changes apply to new sessions.")
    return redirect(url_for(".admin"))

@web.post("/admin/candidate")
@admin_only
def save_candidate():
    f = request.form
    c = db.session.get(Candidate, f.get("id", type=int) or 0)
    if c and f.get("action") == "delete":
        Answer.query.filter_by(candidate_id=c.id).delete()
        Log.query.filter_by(candidate_id=c.id).delete()
        db.session.delete(c)
    elif c:                                                # restart, keeping history
        c.state, c.status = None, "not started"
    else:
        data = {q.key: f[q.key].strip() for q in engine.questions("detail") if f.get(q.key, "").strip()}
        db.session.add(Candidate(data=data))
    db.session.commit()
    return redirect(url_for(".admin"))

@web.get("/admin/export.csv")
@admin_only
def export():
    fields = engine.questions("detail")
    out = io.StringIO()
    w = csv.writer(out)
    safe = lambda v: "'" + v if v[:1] in ("=", "+", "-", "@") else v
    w.writerow(["id", "status", *[q.label for q in fields], "answers"])
    for c in Candidate.query.all():
        replies = " | ".join(f"{a.question} {a.answer}{'' if a.verified else ' (needs review)'}"
                             for a in Answer.query.filter_by(candidate_id=c.id))
        w.writerow([c.id, c.status, *[safe(c.data.get(q.key, "")) for q in fields], safe(replies)])
    return Response(out.getvalue(), mimetype="text/csv", headers={"Content-Disposition": "attachment; filename=candidates.csv"})
