"""Local rule-based checks. Each returns (status, message).
status: ok | missing | wrong | incomplete | unusual (ask the candidate to confirm)."""
import re

TYPOS = {"gmial.com", "gmai.com", "gamil.com", "gmail.co", "yaho.com", "hotnail.com", "outlok.com"}

def gibberish(text):
    return bool(re.search(r"(.)\1{4,}|asdf|qwer|zxcv", text, re.I)) or not any(c.isalnum() for c in text)

def name(v, q):
    if not all(c.isalpha() or c in " .'-" or "\u0900" <= c <= "\u0d7f" for c in v):
        return "wrong", "A name should contain letters only."
    if len(v) < 2 or gibberish(v):
        return "wrong", "That does not look like a name."
    if len(v.split()) < 2:
        return "unusual", "I only have one name."
    return "ok", ""

def email(v, q):
    if not re.fullmatch(r"[\w.%+-]+@(?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,}", v) or ".." in v:
        return "wrong", "That is not a valid email address. It should look like name@example.com."
    local, domain = v.lower().split("@")
    if domain in TYPOS:
        return "unusual", f"The domain {domain} may be misspelt."
    if local in {"test", "abc", "xyz", "hiii"} or len(local) < 3:
        return "unusual", "This email looks unusual."
    return "ok", ""

def phone(v, q):
    d = clean_phone(v)
    if not d.isdigit():
        return "wrong", "A mobile number should contain digits only."
    if len(d) < 10:
        return "incomplete", f"I count only {len(d)} digits. I need 10."
    if len(d) > 10 or d[0] not in "6789":
        return "wrong", "An Indian mobile number has 10 digits and starts with 6, 7, 8 or 9."
    if len(set(d)) == 1 or d in ("9876543210", "6789012345"):
        return "unusual", "This number looks like a placeholder."
    return "ok", ""

def address(v, q):
    if gibberish(v):
        return "wrong", "That does not look like an address."
    if len(v) < 15 or len(re.findall(r"\w+", v)) < 3:
        return "incomplete", "Please add your house name or street, post office and district."
    if not re.search(r"\b[1-9]\d{2}\s?\d{3}\b", v):
        return "unusual", "I could not find a PIN code."
    return "ok", ""

def number(v, q):
    m = re.fullmatch(r"(\d{1,2}(?:\.\d)?)(?:\s*years?)?", v, re.I)
    if not m or float(m[1]) > 60:
        return "wrong", "Please give a number between 0 and 60."
    return "ok", ""

def text(v, q):
    words = re.findall(r"[\w+#']+", v.lower())
    if gibberish(v):
        return "wrong", "I could not understand that answer."
    if len(words) < (q.min_words or 1):
        return "incomplete", "Could you tell me a little more?"
    keys = [k.strip().lower() for k in (q.keywords or "").split(",") if k.strip()]
    if keys and not any(re.search(rf"(?<!\w){re.escape(k)}(?!\w)", v.lower()) for k in keys):
        return "incomplete", "I need a more specific answer."
    return "ok", ""

RULES = {f.__name__: f for f in (name, email, phone, address, number, text)}

def clean_phone(v):
    d = re.sub(r"[\s()-]", "", v)
    return d[3:] if d.startswith("+91") else d

def check(value, question):
    value = (value or "").strip()
    if not value:
        return "missing", f"{question.label} is missing."
    return RULES.get(question.rule, text)(value, question)
