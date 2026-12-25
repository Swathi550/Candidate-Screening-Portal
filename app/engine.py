"""Decides what the character says next. All progress lives in Candidate.state."""
from .models import db, Candidate, Question, Setting, Answer, Log
from .validators import check, clean_phone

YES = {"yes", "y", "yeah", "yep", "correct", "confirm", "ok", "okay", "sure", "right", "yes it is", "thats right", "that's right"}
NO = {"no", "n", "nope", "incorrect", "wrong", "change", "change it", "not correct", "no change it"}
MAX_FOLLOWUPS = 2

def settings():
    return {s.key: s.value for s in Setting.query.all()}

def questions(phase=None):
    q = Question.query.filter_by(phase=phase) if phase else Question.query
    return q.order_by(Question.position, Question.id).all()

def log(c, q, action, old=None, new=None):
    db.session.add(Log(candidate_id=c.id, field=q.label, action=action, old=old, new=new))

def _lower_first(s):
    return s[0].lower() + s[1:] if s else s

def _confirm_prompt(q, value, prefix=""):
    if q.rule == "name":
        msg = f"Thank you! Let me confirm. Is your full name {value}?"
    elif q.rule == "email":
        msg = f"Let me check that. Is {value} correct?"
    elif q.rule == "phone":
        msg = f"I've got that. Is {value} correct?"
    elif q.rule == "address":
        msg = f"Let me confirm your address: {value}. Is that correct?"
    else:
        msg = f"Thank you! Let me confirm. Is {value} correct for your {q.label.lower()}?"
    return f"{prefix} {msg}".strip()

def start(c):
    if not c.state:
        queue = [q.id for q in questions("detail") if check(c.data.get(q.key), q)[0] != "ok"]
        queue += [q.id for q in questions("interview")]
        c.state = {"queue": queue, "stage": "ask", "value": "", "tries": 0}
        c.status = "in progress"
    s = settings()
    if not c.state.get("queue"):
        view = present(c)
        view["say"] = f"Welcome back! Your details are verified and your interview is complete. {s['closing']}"
    else:
        first_q = db.session.get(Question, c.state["queue"][0])
        if first_q and first_q.phase == "detail":
            intro = f"{s['greeting']} Let's quickly verify a few details before we begin."
        else:
            intro = f"{s['greeting']} Your profile details are all verified, so let's begin your interview."
        view = present(c, intro=intro)
    db.session.commit()
    return view

def present(c, say=None, intro=""):
    st = dict(c.state)
    while st["queue"] and not db.session.get(Question, st["queue"][0]):
        st["queue"] = st["queue"][1:]                      # admin removed it
    details = [{"label": q.label, "value": c.data.get(q.key, ""),
                "state": "current" if st["queue"][:1] == [q.id] else "pending" if q.id in st["queue"] else "ok"}
               for q in questions("detail")]
    view = {"details": details, "remaining": len(st["queue"]), "done": not st["queue"]}
    if view["done"]:
        c.state, c.status = st, "completed"
        closing = settings()["closing"]
        return view | {"say": f"{say} {closing}" if say else f"{intro} {closing}".strip()}
    q = db.session.get(Question, st["queue"][0])
    old = c.data.get(q.key)
    if q.phase == "detail" and st["stage"] == "ask" and not say:
        status, why = check(old, q)
        if status == "unusual":                            # possibly right: just confirm it
            st.update(stage="existing", value=old)
            say = f"I have '{old}' on file for your {q.label.lower()}, and {_lower_first(why)} Is that correct?"
        elif status == "missing":
            say = f"Let's start with your {q.label.lower()}. {q.prompt}"
        elif status != "ok":
            say = f"I checked your {q.label.lower()} on file ('{old}'), and {_lower_first(why)} {q.prompt}"
    if st["stage"] in ("confirm", "existing") and not say:
        say = _confirm_prompt(q, st["value"])
    c.state = st
    return view | {"say": f"{intro} {say or q.prompt}".strip(), "label": q.label, "kind": q.rule, "phase": q.phase,
                   "confirm": st["stage"] in ("confirm", "existing")}

def advance(c):
    c.state = {"queue": c.state["queue"][1:], "stage": "ask", "value": "", "tries": 0}
    return present(c)

def answer(c, reply):
    if not c.state:
        return start(c)
    present(c)                                             # drop removed questions
    if not c.state["queue"]:
        return present(c)
    st = dict(c.state)
    q = db.session.get(Question, st["queue"][0])
    reply = reply.strip()

    if st["stage"] in ("confirm", "existing"):
        word = reply.lower().strip(" .!,")
        if word in YES:
            old, new = c.data.get(q.key), st["value"]
            log(c, q, "confirmed" if old == new else "corrected", old, new)
            c.data = {**c.data, q.key: new}
            view = advance(c)
            if not view["done"]:
                if q.phase == "detail" and view.get("phase") == "interview":
                    view["say"] = f"Wonderful! Your details have been verified successfully. Let's proceed to the next stage of your interview. {view['say']}"
                else:
                    view["say"] = f"Perfect. {view['say']}"
        elif word in NO:
            c.state = {**st, "stage": "collect", "value": ""}
            view = present(c, f"No problem. {q.prompt}")
        elif q.phase == "detail" and check(reply, q)[0] in ("ok", "unusual"):
            # Candidate typed a direct correction instead of clicking No.
            value = clean_phone(reply) if q.rule == "phone" else reply
            status, why = check(reply, q)
            c.state = {**st, "stage": "confirm", "value": value}
            view = present(c, _confirm_prompt(q, value, why if status == "unusual" else ""))
        else:
            view = present(c, "Please let me know if that is correct by choosing Yes or No.")
    elif q.phase == "detail":
        status, why = check(reply, q)
        if status in ("ok", "unusual"):
            value = clean_phone(reply) if q.rule == "phone" else reply
            c.state = {**st, "stage": "confirm", "value": value}
            view = present(c, _confirm_prompt(q, value, why if status == "unusual" else ""))
        else:
            log(c, q, f"rejected: {status}", new=reply)
            c.state = {**st, "stage": "collect"}
            view = present(c, f"I noticed an issue: {why} {q.prompt}")
    else:
        full = f"{st['value']} {reply}".strip()            # keep partial answers
        status, why = check(full if q.rule == "text" else reply, q)
        if status != "ok" and st["tries"] < MAX_FOLLOWUPS:
            keep = full if status == "incomplete" and q.rule == "text" else st["value"]
            c.state = {**st, "value": keep, "tries": st["tries"] + 1}
            view = present(c, f"{why} {q.followup or q.prompt}")
        else:
            saved = full if q.rule == "text" else reply
            db.session.add(Answer(candidate_id=c.id, question=q.prompt, answer=saved, verified=status == "ok"))
            view = advance(c)
    db.session.commit()
    return view
