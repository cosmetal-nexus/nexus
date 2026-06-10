"""
NEXUS BACKEND v1.0 - FastAPI
Interpreta i comandi vocali lato server.
Nessuna credenziale esterna richiesta. Pronto per Render.
"""
import re
import datetime
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

app = FastAPI(title="Nexus Backend", version="1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class Cmd(BaseModel):
    text: str
    lang: str = "it-IT"


def norm(s: str) -> str:
    s = (s or "").lower()
    for a, b in [("à", "a"), ("á", "a"), ("è", "e"), ("é", "e"), ("ì", "i"),
                 ("í", "i"), ("ò", "o"), ("ó", "o"), ("ù", "u"), ("ú", "u")]:
        s = s.replace(a, b)
    s = re.sub(r"[^a-z0-9+: ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "nexus-backend", "version": "1.0"}


@app.post("/api/interpret")
def interpret(cmd: Cmd):
    """Interpreta il comando: l'esecuzione avviene sul telefono."""
    t = norm(cmd.text)
    if not t:
        return {"intent": "none"}

    if re.search(r"\bche or[ae]\b", t) or re.search(r"\bwhat time\b", t):
        now = datetime.datetime.now()
        return {"intent": "time", "hour": now.hour, "minute": now.minute}
    if re.search(r"che giorno|data di oggi|what day|today s date", t):
        return {"intent": "date"}

    m = re.match(
        r"(?:manda |invia |send )?(?:un )?(?:messaggio )?whats?app "
        r"(?:vocale )?(?:a |per |to )([a-z ]+?)"
        r"(?: che dice | dicendo | digli che | digli | dille che | saying |[:,] ?)(.+)", t)
    if m:
        return {"intent": "whatsapp_msg", "name": m.group(1).strip(),
                "message": m.group(2).strip()}

    m = re.match(r"whats?app (?:a |per |con |to )(.+)", t)
    if m:
        return {"intent": "whatsapp_chat", "name": m.group(1).strip()}

    m = re.match(r"(?:chiama(?:mi)?|telefona a?|fai una chiamata a|call)\s+(.+)", t)
    if m:
        who = re.sub(r"\bsu whats?app\b", "", m.group(1))
        who = re.sub(r"^(il|lo|la|l) ", "", who).strip()
        via_wa = "whatsapp" in m.group(1)
        if re.match(r"^\+?\d[\d ]{4,}$", who):
            return {"intent": "call_number", "number": who.replace(" ", "")}
        return {"intent": "call_wa" if via_wa else "call", "name": who}

    m = re.match(r"facetime (?:a |con |with )?(.+)", t)
    if m:
        return {"intent": "facetime", "name": m.group(1).strip()}

    m = re.match(r"(?:da ora |da adesso )?ti chiami (.+)", t) or re.match(r"(?:da ora |da adesso )?ti chiamo (.+)", t)
    if m:
        return {"intent": "rename", "name": m.group(1).strip().title()}

    if re.search(r"cancello|allarme|inserisci|disinserisci|telecamer", t):
        return {"intent": "domotics", "phrase": t}

    m = re.match(r"(?:apri(?:mi)?|avvia|lancia|vai su|open|launch)\s+"
                 r"(?:l[ae] |il |lo |i |gli |un[ao]? |l|the )?(.+)", t)
    if m:
        return {"intent": "open_app", "name": m.group(1).strip()}

    if re.search(r"cosa sai fare|aiuto|comandi|come funzioni|help", t):
        return {"intent": "help"}

    return {"intent": "unknown", "text": t}


@app.get("/")
def root():
    return {"service": "Nexus Backend", "status": "ok", "docs": "/docs"}
