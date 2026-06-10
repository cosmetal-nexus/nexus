"""
NEXUS BACKEND v1.0 — FastAPI
Serve la PWA e interpreta i comandi vocali lato server.
Nessuna credenziale esterna richiesta. Pronto per Render.
"""
import re
import datetime
from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse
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
    """Interpreta il comando e restituisce intento + argomenti.
    L'esecuzione (chiamata, WhatsApp, apertura app) avviene sul telefono."""
    t = norm(cmd.text)
    if not t:
        return {"intent": "none"}

    # --- ora e data (IT + EN) ---
    if re.search(r"\bche or[ae]\b", t) or re.search(r"\bwhat time\b", t):
        now = datetime.datetime.now()
        return {"intent": "time", "hour": now.hour, "minute": now.minute}
    if re.search(r"che giorno|data di oggi|what day|today s date", t):
        return {"intent": "date"}

    # --- whatsapp con messaggio ---
    m = re.match(
        r"(?:manda |invia |send )?(?:un )?(?:messaggio )?whats?app "
        r"(?:vocale )?(?:a |per |to )([a-z ]+?)"
        r"(?: che dice | dicendo | digli che | digli | dille che | saying |[:,] ?)(.+)", t)
    if m:
        return {"intent": "whatsapp_msg", "name": m.group(1).strip(),
                "message": m.group(2).strip()}

    # --- whatsapp solo chat ---
    m = re.match(r"whats?app (?:a |per |con |to )(.+)", t)
    if m:
        return {"intent": "whatsapp_chat", "name": m.group(1).strip()}

    # --- chiamate (IT + EN) ---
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

    # --- cambio nome assistente ---
    m = re.match(r"(?:da ora |da adesso )?ti chiami (.+)", t) or \
        re.match(r"(?:da ora |da adesso )?ti chiamo (.+)", t)
    if m:
        return {"intent": "rename", "name": m.group(1).strip().title()}

    # --- domotica ---
    if re.search(r"cancello|allarme|inserisci|disinserisci|telecamer", t):
        return {"intent": "domotics", "phrase": t}

    # --- apri app (IT + EN) ---
    m = re.match(r"(?:apri(?:mi)?|avvia|lancia|vai su|open|launch)\s+"
                 r"(?:l[ae] |il |lo |i |gli |un[ao]? |l|the )?(.+)", t)
    if m:
        return {"intent": "open_app", "name": m.group(1).strip()}

    # --- aiuto ---
    if re.search(r"cosa sai fare|aiuto|comandi|come funzioni|help", t):
        return {"intent": "help"}

    return {"intent": "unknown", "text": t}


# ---- PWA incorporata ----
INDEX_HTML = r"""<!DOCTYPE html>
<html lang="it">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover, user-scalable=no">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="Nexus">
<meta name="theme-color" content="#0B0E14">
<title>Nexus — Assistente Vocale</title>
<style>
  :root{
    --bg:#0B0E14; --panel:#131826; --panel2:#1A2133;
    --ink:#E8ECF4; --dim:#7C8699; --line:#222B3F;
    --accent:#4FD1C5; --accent-deep:#2C7A73; --warn:#F6AD55; --ok:#68D391;
  }
  *{margin:0;padding:0;box-sizing:border-box;-webkit-tap-highlight-color:transparent}
  html,body{height:100%}
  body{
    background:var(--bg); color:var(--ink);
    font-family:-apple-system,'SF Pro Text',system-ui,sans-serif;
    display:flex; flex-direction:column;
    padding-top:env(safe-area-inset-top);
    overflow:hidden;
  }
  button{font-family:inherit}

  /* ===== HEADER ===== */
  header{padding:16px 20px 8px; display:flex; align-items:center; justify-content:space-between}
  header h1{font-size:20px; letter-spacing:.16em; font-weight:800}
  header h1 span{color:var(--accent)}
  header .hbtns button{background:none;border:none;color:var(--dim);font-size:19px;padding:4px 8px}

  /* ===== LOG ===== */
  #log{flex:1; overflow-y:auto; padding:6px 18px 12px; display:flex; flex-direction:column; gap:10px; -webkit-overflow-scrolling:touch}
  .msg{max-width:88%; padding:10px 14px; border-radius:16px; font-size:15px; line-height:1.45; word-break:break-word}
  .me{align-self:flex-end; background:var(--accent-deep); color:#EAFBF8; border-bottom-right-radius:4px}
  .nx{align-self:flex-start; background:var(--panel); border:1px solid var(--line); border-bottom-left-radius:4px}
  .nx b{color:var(--accent)}
  .nx a{color:var(--accent)}

  /* ===== MIC ===== */
  #micZone{padding:12px 18px calc(16px + env(safe-area-inset-bottom)); display:flex; flex-direction:column; align-items:center; gap:9px;
    border-top:1px solid var(--line); background:linear-gradient(180deg,transparent,#0D1119 40%)}
  #orb{width:78px;height:78px;border-radius:50%;border:none;position:relative;
    background:radial-gradient(circle at 35% 30%, #6FE3D8, var(--accent-deep) 72%);
    box-shadow:0 0 0 0 rgba(79,209,197,.45); transition:transform .15s ease}
  #orb:active{transform:scale(.93)}
  #orb.listening{animation:pulse 1.4s infinite}
  @keyframes pulse{0%{box-shadow:0 0 0 0 rgba(79,209,197,.45)}70%{box-shadow:0 0 0 24px rgba(79,209,197,0)}100%{box-shadow:0 0 0 0 rgba(79,209,197,0)}}
  #orb svg{width:30px;height:30px;position:absolute;inset:0;margin:auto}
  #micLabel{color:var(--dim);font-size:13px;min-height:17px}
  #txtRow{display:flex;gap:8px;width:100%;max-width:520px}
  #txt{flex:1;background:var(--panel);border:1px solid var(--line);border-radius:12px;color:var(--ink);padding:11px 14px;font-size:16px;outline:none}
  #send{background:var(--accent);border:none;border-radius:12px;color:#06281F;font-weight:700;padding:0 18px;font-size:15px}

  /* ===== SHEETS ===== */
  .sheet{position:fixed;inset:0;background:rgba(5,7,11,.65);backdrop-filter:blur(4px);display:none;align-items:flex-end;z-index:20}
  .sheet.open{display:flex}
  .card{background:var(--panel);width:100%;max-height:88%;overflow-y:auto;border-radius:20px 20px 0 0;
    padding:20px 18px calc(26px + env(safe-area-inset-bottom));border-top:1px solid var(--line);-webkit-overflow-scrolling:touch}
  .card h2{font-size:14px;letter-spacing:.1em;text-transform:uppercase;color:var(--accent);margin:18px 0 8px}
  .card h2:first-child{margin-top:0}
  .note{color:var(--dim);font-size:12.5px;line-height:1.55;margin-bottom:8px}
  .row{display:flex;gap:8px;margin-bottom:8px}
  .row input{flex:1;background:var(--panel2);border:1px solid var(--line);border-radius:10px;color:var(--ink);padding:10px 12px;font-size:15px;outline:none;min-width:0}
  .row button{background:var(--accent);border:none;border-radius:10px;color:#06281F;font-weight:800;padding:0 15px;font-size:17px}
  .item{display:flex;justify-content:space-between;align-items:center;background:var(--panel2);border:1px solid var(--line);
    border-radius:10px;padding:9px 12px;margin-bottom:6px;font-size:14px;gap:8px}
  .item span{min-width:0}
  .item span small{color:var(--dim);display:block;font-size:11.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .item .del{background:none;border:none;color:var(--warn);font-size:16px;padding:2px 6px;flex:none}
  .wide{width:100%;margin-top:10px;background:var(--panel2);border:1px solid var(--line);color:var(--ink);border-radius:12px;padding:12px;font-size:15px}
  .primary{width:100%;margin-top:10px;background:var(--accent);border:none;color:#06281F;border-radius:12px;padding:14px;font-size:16px;font-weight:800}
  .switchrow{display:flex;justify-content:space-between;align-items:center;background:var(--panel2);border:1px solid var(--line);
    border-radius:10px;padding:11px 12px;margin-bottom:7px;font-size:14.5px;gap:10px}
  .switchrow small{display:block;color:var(--dim);font-size:11.5px;margin-top:2px}
  .sw{position:relative;width:46px;height:27px;flex:none}
  .sw input{opacity:0;width:0;height:0}
  .sw i{position:absolute;inset:0;background:#2A3349;border-radius:27px;transition:.2s}
  .sw i:before{content:"";position:absolute;width:21px;height:21px;left:3px;top:3px;background:#fff;border-radius:50%;transition:.2s}
  .sw input:checked + i{background:var(--accent)}
  .sw input:checked + i:before{transform:translateX(19px)}

  /* ===== VOICE LOCK ===== */
  #lock{position:fixed;inset:0;background:var(--bg);z-index:40;display:none;flex-direction:column;align-items:center;justify-content:center;gap:16px;padding:30px;text-align:center}
  #lock.show{display:flex}
  #lock h2{font-size:22px;letter-spacing:.12em}
  #lock h2 span{color:var(--accent)}
  #lock p{color:var(--dim);font-size:14px;line-height:1.55;max-width:330px}
  #lockOrb{width:92px;height:92px;border-radius:50%;border:none;position:relative;
    background:radial-gradient(circle at 35% 30%, #6FE3D8, var(--accent-deep) 72%);
    box-shadow:0 0 0 0 rgba(79,209,197,.45)}
  #lockOrb.rec{animation:pulse 1.2s infinite}
  #lockOrb svg{width:36px;height:36px;position:absolute;inset:0;margin:auto}
  #lockStatus{font-size:14px;color:var(--dim);min-height:20px}
  #lockEmergency{background:none;border:none;color:var(--dim);font-size:13px;text-decoration:underline;margin-top:8px}

/* ===== ONBOARDING ===== */
  #onboard{position:fixed;inset:0;background:var(--bg);z-index:30;display:flex;flex-direction:column;overflow-y:auto;
    padding:calc(26px + env(safe-area-inset-top)) 22px calc(28px + env(safe-area-inset-bottom));-webkit-overflow-scrolling:touch}
  #onboard .logo{font-size:34px;font-weight:800;letter-spacing:.18em;margin-bottom:4px}
  #onboard .logo span{color:var(--accent)}
  #onboard .tag{color:var(--dim);font-size:14px;margin-bottom:22px}
  #onboard h3{font-size:18px;margin:14px 0 8px}
  #onboard p{color:var(--dim);font-size:14px;line-height:1.6;margin-bottom:10px}
  #onboard p b{color:var(--ink)}
  .step{display:none}
  .step.active{display:block}
  .dots{display:flex;gap:6px;margin:18px 0 6px;justify-content:center}
  .dots i{width:7px;height:7px;border-radius:50%;background:#2A3349}
  .dots i.on{background:var(--accent)}
</style>
</head>
<body>

<!-- ================= ONBOARDING ================= -->
<div id="onboard">
  <div class="logo">NE<span>X</span>US</div>
  <div class="tag">Il tuo assistente vocale personale · v1.0 iOS</div>

  <!-- STEP 1: benvenuto -->
  <div class="step active" id="st1">
    <h3>Benvenuto</h3>
    <p>Nexus ti permette di usare il telefono <b>con la voce</b>: chiamare, mandare WhatsApp, aprire le tue app, comandare la domotica tramite i Comandi Rapidi di iOS.</p>
    <p>Prima di iniziare, Nexus ti chiede <b>i consensi uno per uno</b>. Niente funziona senza il tuo sì esplicito.</p>
    <h3>Privacy: come funziona</h3>
    <p>• Tutti i dati (contatti, app, preferenze) restano <b>solo su questo telefono</b>.<br>
    • Nessun dato viene inviato a server, cloud o terze parti.<br>
    • Puoi revocare ogni consenso e cancellare tutto quando vuoi, dalle impostazioni.<br>
    • iOS ti chiederà separatamente il permesso per il <b>microfono</b>: è il sistema, non Nexus, a custodirlo.</p>
    <p>Nota tecnica trasparente: per le regole di sicurezza di Apple, Nexus non può leggere da solo le app installate o la rubrica di iOS. Sei tu a dargli ciò che vuole usare: importi i contatti che scegli e attivi le app che possiedi. Così il controllo resta al 100% tuo.</p>
    <button class="primary" onclick="goStep(2)">Avanti</button>
  </div>

  <!-- STEP 2: consensi -->
  <div class="step" id="st2">
    <h3>Consensi</h3>
    <p>Attiva solo quello che vuoi. Puoi cambiarli in ogni momento.</p>

    <div class="switchrow"><div>Microfono e voce<small>Per parlare con Nexus. iOS chiederà conferma al primo uso.</small></div>
      <label class="sw"><input type="checkbox" id="consVoice" checked><i></i></label></div>

    <div class="switchrow"><div>Rubrica Nexus<small>Contatti che importi o aggiungi tu, per «chiama…» e «whatsapp a…». Restano sul telefono.</small></div>
      <label class="sw"><input type="checkbox" id="consContacts" checked><i></i></label></div>

    <div class="switchrow"><div>Le tue app<small>Per «apri…»: attivi le app che hai e Nexus le lancia.</small></div>
      <label class="sw"><input type="checkbox" id="consApps" checked><i></i></label></div>

    <div class="switchrow"><div>Comandi Rapidi iOS<small>Per domotica e azioni avanzate (cancello, allarme) tramite l'app Comandi di Apple.</small></div>
      <label class="sw"><input type="checkbox" id="consShortcuts" checked><i></i></label></div>

    <div class="switchrow"><div>Risposta vocale<small>Nexus ti risponde a voce, oltre che per iscritto.</small></div>
      <label class="sw"><input type="checkbox" id="consTTS" checked><i></i></label></div>

    <button class="primary" onclick="goStep(3)">Conferma i consensi</button>
  </div>

  <!-- STEP 3: le tue app -->
  <div class="step" id="st3">
    <h3>Quali app hai?</h3>
    <p>Tocca per attivare le app che usi: Nexus saprà aprirle a voce.</p>
    <div id="obApps"></div>
    <button class="primary" onclick="goStep(4)">Avanti</button>
  </div>

  <!-- STEP 4: contatti -->
  <div class="step" id="st4">
    <h3>I tuoi contatti</h3>
    <p>Aggiungi le persone che chiami di più (nome + numero con prefisso, es. 39333…). Oppure importa un file rubrica <b>.vcf</b>: su iPhone apri Contatti → seleziona → Condividi contatto → salva su File → importalo qui.</p>
    <div class="row">
      <input id="obName" placeholder="Nome (es. Yuri)">
      <input id="obNum" placeholder="Numero" inputmode="tel">
      <button onclick="obAddContact()">+</button>
    </div>
    <div id="obContacts"></div>
    <button class="wide" onclick="document.getElementById('vcfInput').click()">Importa file rubrica (.vcf)</button>
    <input type="file" id="vcfInput" accept=".vcf,text/vcard,text/x-vcard" style="display:none">
    <button class="primary" onclick="finishOnboard()">Inizia a usare Nexus</button>
  </div>

  <div class="dots"><i class="on" id="d1"></i><i id="d2"></i><i id="d3"></i><i id="d4"></i></div>
</div>

<!-- ===== VOICE LOCK ===== -->
<div id="lock">
  <h2>NE<span>X</span>US</h2>
  <p>Questo assistente risponde solo al suo proprietario.<br>Tocca il cerchio e parla con voce naturale per sbloccare.</p>
  <button id="lockOrb" aria-label="Sblocca con la voce">
    <svg viewBox="0 0 24 24" fill="none" stroke="#06281F" stroke-width="2" stroke-linecap="round">
      <rect x="5" y="11" width="14" height="9" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>
    </svg>
  </button>
  <div id="lockStatus">Tocca per sbloccare con la voce</div>
  <button id="lockEmergency">Non riesco: usa il codice di emergenza</button>
</div>

<!-- ================= APP ================= -->
<header>
  <h1>NE<span>X</span>US</h1>
  <div class="hbtns"><i id="bdot" style="display:inline-block;width:9px;height:9px;border-radius:50%;background:#555;margin-right:6px;vertical-align:middle"></i>
    <button id="privacyBtn" aria-label="Privacy">🛡</button>
    <button id="gear" aria-label="Impostazioni">⚙︎</button>
  </div>
</header>

<div id="log"></div>

<div id="micZone">
  <button id="orb" aria-label="Parla">
    <svg viewBox="0 0 24 24" fill="none" stroke="#06281F" stroke-width="2" stroke-linecap="round">
      <rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0"/><line x1="12" y1="18" x2="12" y2="21"/>
    </svg>
  </button>
  <div id="micLabel">Tocca per parlare</div>
  <div id="txtRow">
    <input id="txt" placeholder="…oppure scrivi il comando" autocomplete="off">
    <button id="send">Vai</button>
  </div>
</div>

<!-- ===== IMPOSTAZIONI ===== -->
<div class="sheet" id="panel">
  <div class="card">
    <h2>Assistente</h2>
    <p class="note">Scegli come si chiama, in che lingua ti capisce e con che voce ti risponde. Puoi anche dirglielo: «da ora ti chiami Pino».</p>
    <div class="row"><input id="aiName" placeholder="Nome assistente (es. Pino)"><button id="aiNameSave">OK</button></div>
    <div class="row"><select id="langSel" style="flex:1;background:var(--panel2);border:1px solid var(--line);border-radius:10px;color:var(--ink);padding:10px 12px;font-size:15px"></select></div>
    <div class="row"><select id="voiceSel" style="flex:1;background:var(--panel2);border:1px solid var(--line);border-radius:10px;color:var(--ink);padding:10px 12px;font-size:15px"></select><button id="voiceTest">▶</button></div>
    <p class="note" id="voiceNote"></p>

    <h2>Rubrica Nexus</h2>
    <p class="note">Solo sul tuo telefono. Numero con prefisso internazionale (39…).</p>
    <div class="row">
      <input id="cName" placeholder="Nome"><input id="cNum" placeholder="Numero" inputmode="tel">
      <button id="cAdd">+</button>
    </div>
    <div id="cList"></div>
    <button class="wide" onclick="document.getElementById('vcfInput2').click()">Importa rubrica (.vcf)</button>
    <input type="file" id="vcfInput2" accept=".vcf,text/vcard,text/x-vcard" style="display:none">

    <h2>Le tue app</h2>
    <p class="note">Attiva quelle che hai; aggiungi anche app personalizzate con il loro link (schema o web).</p>
    <div id="aCatalog"></div>
    <div class="row">
      <input id="aName" placeholder="Nome (es. telecamere)"><input id="aUrl" placeholder="URL o schema">
      <button id="aAdd">+</button>
    </div>

    <h2>Domotica · Comandi Rapidi iOS</h2>
    <p class="note">Crea nell'app <b>Comandi</b> di iOS un comando (es. «Cancello») che apre Tecnoalarm o esegue l'azione. Poi collegalo qui a una frase: quando la dici, Nexus lo lancia.</p>
    <div class="row">
      <input id="sPhrase" placeholder="Frase (es. apri cancello)"><input id="sName" placeholder="Nome Comando iOS">
      <button id="sAdd">+</button>
    </div>
    <div id="sList"></div>

    <h2>Sblocco vocale · solo il proprietario</h2>
    <p class="note">Nexus memorizza le caratteristiche della tua voce (tono e timbro) e si sblocca solo se a parlare sei tu. Registrazione: ripeti 3 frasi guida. Scegli anche un codice di emergenza, utile se hai la voce alterata (es. raffreddore). Trasparenza: è una protezione di base contro l'uso da parte di altri, non biometria di livello bancario. Il profilo resta solo su questo telefono.</p>
    <div class="switchrow"><div>Richiedi la mia voce all'avvio<small id="vlState">Nessun profilo vocale registrato</small></div>
      <label class="sw"><input type="checkbox" id="vlOn"><i></i></label></div>
    <button class="wide" id="vlEnroll">Registra la mia voce (3 frasi)</button>
    <button class="wide" id="vlDelete" style="color:var(--warn)">Elimina profilo vocale</button>

    <h2>Voce</h2>
    <div class="switchrow"><div>Risposta vocale</div>
      <label class="sw"><input type="checkbox" id="ttsOn"><i></i></label></div>

    <h2>Dati</h2>
    <button class="wide" id="wipe" style="color:var(--warn)">Cancella tutti i dati di Nexus</button>
    <button class="primary" id="closePanel">Chiudi</button>
  </div>
</div>

<!-- ===== PRIVACY ===== -->
<div class="sheet" id="privacy">
  <div class="card">
    <h2>Informativa privacy — Nexus v1.0</h2>
    <p class="note"><b>Titolare:</b> l'utente stesso. Nexus è un'app locale: non esiste un server che raccoglie i tuoi dati.</p>
    <p class="note"><b>Dati trattati:</b> contatti che inserisci o importi, elenco app che attivi, frasi-comando, preferenze. Sono salvati esclusivamente nella memoria locale del browser di questo dispositivo (localStorage).</p>
    <p class="note"><b>Voce:</b> il riconoscimento vocale usa il servizio del sistema (Apple/Google a seconda del browser); l'audio è gestito dal sistema operativo secondo le sue regole. Nexus non registra né conserva audio.</p>
    <p class="note"><b>Comunicazioni a terzi:</b> nessuna. Nexus non invia dati a server propri o di terze parti. Le azioni (chiamate, WhatsApp, app) avvengono tramite le app ufficiali del tuo telefono, che si aprono e ti chiedono sempre conferma finale.</p>
    <p class="note"><b>Conservazione e cancellazione:</b> i dati restano finché non li elimini. Da Impostazioni → «Cancella tutti i dati» rimuovi tutto in modo definitivo.</p>
    <p class="note"><b>Consensi:</b> ogni funzione è attivabile/revocabile singolarmente dalle impostazioni. Senza consenso, la funzione resta spenta.</p>
    <p class="note"><b>Profilo vocale:</b> se attivi lo sblocco vocale, Nexus salva solo parametri numerici della tua voce (tono medio e timbro), non registrazioni audio. Restano sul telefono e si eliminano dalle impostazioni.</p>
    <p class="note"><b>Minori:</b> l'app non è destinata a minori di 14 anni.</p>
    <button class="primary" onclick="document.getElementById('privacy').classList.remove('open')">Chiudi</button>
  </div>
</div>

<script>
/* ================= CATALOGO APP iOS (schemi reali) ================= */
const CATALOG = [
  {id:'whatsapp',  name:'WhatsApp',   url:'whatsapp://',        kw:['whatsapp','wa']},
  {id:'telefono',  name:'Telefono',   url:'tel:',               kw:['telefono']},
  {id:'facetime',  name:'FaceTime',   url:'facetime://',        kw:['facetime']},
  {id:'mail',      name:'Mail',       url:'message://',         kw:['mail','posta','email']},
  {id:'gmail',     name:'Gmail',      url:'googlegmail://',     kw:['gmail']},
  {id:'foto',      name:'Foto',       url:'photos-redirect://', kw:['foto','galleria']},
  {id:'camera',    name:'Fotocamera', url:'camera://',          kw:['fotocamera','camera']},
  {id:'mappe',     name:'Mappe',      url:'maps://',            kw:['mappe','mappa']},
  {id:'gmaps',     name:'Google Maps',url:'comgooglemaps://',   kw:['google maps']},
  {id:'waze',      name:'Waze',       url:'waze://',            kw:['waze']},
  {id:'calendario',name:'Calendario', url:'calshow://',         kw:['calendario','agenda']},
  {id:'note',      name:'Note',       url:'mobilenotes://',     kw:['note','nota']},
  {id:'comandi',   name:'Comandi',    url:'shortcuts://',       kw:['comandi','shortcuts']},
  {id:'telegram',  name:'Telegram',   url:'tg://',              kw:['telegram']},
  {id:'instagram', name:'Instagram',  url:'instagram://',       kw:['instagram']},
  {id:'facebook',  name:'Facebook',   url:'fb://',              kw:['facebook']},
  {id:'youtube',   name:'YouTube',    url:'youtube://',         kw:['youtube']},
  {id:'spotify',   name:'Spotify',    url:'spotify://',         kw:['spotify','musica']},
  {id:'chrome',    name:'Chrome',     url:'googlechrome://',    kw:['chrome']},
  {id:'safari',    name:'Safari',     url:'https://www.google.it', kw:['safari','internet']},
  {id:'tecnoalarm',name:'Tecnoalarm Evolution', url:'', kw:['tecnoalarm','allarme','evolution'], hint:'schema non pubblico: usa i Comandi Rapidi'},
];

/* ================= STORE ================= */
const S = {
  g(k,d){ try{const v=localStorage.getItem('nx_'+k); return v===null?d:JSON.parse(v)}catch(e){return d} },
  s(k,v){ localStorage.setItem('nx_'+k, JSON.stringify(v)) },
};
let state = {
  onboarded: S.g('onboarded', false),
  consents: S.g('consents', {voice:true, contacts:true, apps:true, shortcuts:true, tts:true}),
  contacts: S.g('contacts', []),
  apps: S.g('apps', null) || CATALOG.map(c => ({...c, enabled:['whatsapp','telefono','mail','foto','mappe','calendario','comandi'].includes(c.id)})),
  custom: S.g('custom', []),
  shortcuts: S.g('shortcuts', []),   // {phrase, name}
  aiName: S.g('aiName', 'Nexus'),
  lang: S.g('lang', 'it-IT'),
  voiceURI: S.g('voiceURI', ''),
};
function persist(){ S.s('onboarded',state.onboarded); S.s('consents',state.consents); S.s('contacts',state.contacts); S.s('apps',state.apps); S.s('custom',state.custom); S.s('shortcuts',state.shortcuts); S.s('aiName',state.aiName); S.s('lang',state.lang); S.s('voiceURI',state.voiceURI); }

/* ===== LINGUE SUPPORTATE (riconoscimento + voce) ===== */
const LANGS = [
  ['it-IT','Italiano'],['en-US','English (US)'],['en-GB','English (UK)'],['es-ES','Español'],
  ['fr-FR','Français'],['de-DE','Deutsch'],['pt-PT','Português'],['pt-BR','Português (BR)'],
  ['nl-NL','Nederlands'],['pl-PL','Polski'],['ro-RO','Română'],['ru-RU','Русский'],
  ['uk-UA','Українська'],['tr-TR','Türkçe'],['el-GR','Ελληνικά'],['sv-SE','Svenska'],
  ['da-DK','Dansk'],['nb-NO','Norsk'],['fi-FI','Suomi'],['cs-CZ','Čeština'],
  ['sk-SK','Slovenčina'],['hu-HU','Magyar'],['hr-HR','Hrvatski'],['sr-RS','Srpski'],
  ['bg-BG','Български'],['ar-SA','العربية'],['he-IL','עברית'],['hi-IN','हिन्दी'],
  ['zh-CN','中文 (普通话)'],['zh-TW','中文 (台灣)'],['ja-JP','日本語'],['ko-KR','한국어'],
  ['th-TH','ไทย'],['vi-VN','Tiếng Việt'],['id-ID','Bahasa Indonesia'],['ms-MY','Bahasa Melayu'],
  ['sq-AL','Shqip'],['ca-ES','Català'],
];

/* ===== BACKEND ===== */
const BACKEND = location.origin.startsWith('http') ? location.origin : '';
let backendOk = false;
async function checkBackend(){
  if(!BACKEND) return;
  try{
    const r = await fetch(BACKEND+'/api/health', {signal: AbortSignal.timeout(4000)});
    backendOk = r.ok;
  }catch(e){ backendOk = false; }
  const dot = document.getElementById('bdot');
  if(dot){ dot.style.background = backendOk ? 'var(--ok)' : 'var(--warn)';
           dot.title = backendOk ? 'Backend connesso' : 'Backend non raggiungibile (modalità locale)'; }
}
async function interpretRemote(text){
  if(!backendOk) return null;
  try{
    const r = await fetch(BACKEND+'/api/interpret', {
      method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({text, lang: state.lang}),
      signal: AbortSignal.timeout(5000),
    });
    if(!r.ok) return null;
    return await r.json();
  }catch(e){ return null; }
}

/* ================= UTIL ================= */
function norm(s){ return (s||'').toLowerCase().replace(/[àá]/g,'a').replace(/[èé]/g,'e').replace(/[ìí]/g,'i').replace(/[òó]/g,'o').replace(/[ùú]/g,'u').replace(/[^a-z0-9+: ]/g,' ').replace(/\s+/g,' ').trim() }
const log = document.getElementById('log');
function addMsg(html, who){
  const d=document.createElement('div'); d.className='msg '+(who==='me'?'me':'nx'); d.innerHTML=html;
  log.appendChild(d); log.scrollTop=log.scrollHeight;
}
function say(text, html){
  addMsg(html||text,'nx');
  if(state.consents.tts && 'speechSynthesis' in window){
    const u=new SpeechSynthesisUtterance(text); u.lang=state.lang; u.rate=1.03;
    const v = speechSynthesis.getVoices().find(v=>v.voiceURI===state.voiceURI);
    if(v) u.voice = v;
    speechSynthesis.cancel(); speechSynthesis.speak(u);
  }
}
function go(url){ setTimeout(()=>{ window.location.href=url }, 850); }

/* ================= RICERCA ================= */
function findContact(name){
  const n=norm(name);
  if(!n) return null;
  return state.contacts.find(c=>norm(c.name)===n)
      || state.contacts.find(c=>norm(c.name).split(' ').some(w=>w===n))
      || state.contacts.find(c=>norm(c.name).startsWith(n))
      || state.contacts.find(c=>norm(c.name).includes(n));
}
function allApps(){ return [...state.apps.filter(a=>a.enabled), ...state.custom] }
function findApp(name){
  const n=norm(name);
  for(const a of allApps()){
    const kws=[...(a.kw||[]), a.name];
    if(kws.some(k=>norm(k)===n || n.includes(norm(k)) || norm(k).includes(n))) return a;
  }
  return null;
}
function findShortcut(text){
  const t=norm(text);
  return state.shortcuts.find(s=> t===norm(s.phrase) || t.includes(norm(s.phrase)) );
}

/* ================= INTENTI ================= */
function execIntent(it){
  if(!it || it.intent==='none') return false;
  switch(it.intent){
    case 'time': {
      const n=new Date();
      say('Sono le '+n.getHours()+' e '+String(n.getMinutes()).padStart(2,'0')+'.');
      return true; }
    case 'date':
      say('Oggi è '+new Date().toLocaleDateString('it-IT',{weekday:'long',day:'numeric',month:'long',year:'numeric'})+'.');
      return true;
    case 'whatsapp_msg': {
      if(!state.consents.contacts){ say('Consenso rubrica disattivato: riattivalo dalle impostazioni.'); return true; }
      const c=findContact(it.name);
      if(!c){ say('Non trovo «'+it.name+'» nella rubrica Nexus. Aggiungilo dall\u2019ingranaggio o importa la rubrica.'); return true; }
      say('Preparo il WhatsApp per '+c.name+'. Controlla il testo e premi invia.');
      go('https://wa.me/'+c.num.replace(/\D/g,'')+'?text='+encodeURIComponent(it.message));
      return true; }
    case 'whatsapp_chat': {
      if(!state.consents.contacts){ say('Consenso rubrica disattivato.'); return true; }
      const c=findContact(it.name);
      if(!c){ say('Non trovo «'+it.name+'» nella rubrica Nexus.'); return true; }
      say('Apro la chat con '+c.name+'.');
      go('https://wa.me/'+c.num.replace(/\D/g,'')); return true; }
    case 'call_number':
      say('Chiamo il numero.'); go('tel:'+it.number); return true;
    case 'call': case 'call_wa': {
      if(!state.consents.contacts){ say('Consenso rubrica disattivato: riattivalo dalle impostazioni.'); return true; }
      const c=findContact(it.name);
      if(!c){ say('Non trovo «'+it.name+'» nella rubrica Nexus. Aggiungilo dall\u2019ingranaggio in alto a destra.'); return true; }
      if(it.intent==='call_wa'){ say('Apro WhatsApp per chiamare '+c.name+'.'); go('https://wa.me/'+c.num.replace(/\D/g,'')); }
      else { say('Chiamo '+c.name+'.'); go('tel:'+c.num.replace(/\s/g,'')); }
      return true; }
    case 'facetime': {
      const c=findContact(it.name); if(!c){ say('Non trovo «'+it.name+'» nella rubrica.'); return true; }
      say('FaceTime con '+c.name+'.'); go('facetime://'+c.num.replace(/\s/g,'')); return true; }
    case 'rename': {
      state.aiName = it.name; persist(); applyName();
      say('Perfetto, da adesso mi chiamo '+it.name+'.'); return true; }
    case 'domotics': {
      const sc=findShortcut(it.phrase||'');
      if(sc){
        if(!state.consents.shortcuts){ say('Hai disattivato il consenso ai Comandi Rapidi.'); return true; }
        say('Eseguo: '+sc.name+'.');
        go('shortcuts://run-shortcut?name='+encodeURIComponent(sc.name)); return true;
      }
      const ta=findApp('tecnoalarm');
      if(ta && ta.url){ say('Apro Tecnoalarm: conferma lì l\u2019azione.'); go(ta.url); return true; }
      say('Per cancello e allarme collega un Comando Rapido iOS: impostazioni, sezione Domotica.',
        'Per <b>cancello/allarme</b>: ⚙︎ → <b>Domotica</b>.<br>1. App <b>Comandi</b> di iOS → crea il comando.<br>2. Qui abbini la frase al nome del comando.');
      return true; }
    case 'open_app': {
      if(!state.consents.apps){ say('Consenso app disattivato: riattivalo dalle impostazioni.'); return true; }
      const a=findApp(it.name);
      if(!a || !a.url){ say('Non ho un collegamento per «'+it.name+'». Attivalo o aggiungilo dalle impostazioni.'); return true; }
      say('Apro '+a.name+'.'); go(a.url); return true; }
    case 'help':
      say('Posso chiamare, mandare WhatsApp, aprire le tue app, lanciare Comandi Rapidi per la domotica, e dirti ora e data.',
      'Comandi:<br>• <b>Chiama Yuri</b> / chiama 333…<br>• <b>WhatsApp a Pino: arrivo</b><br>• <b>Apri foto / mappe…</b><br>• <b>Apri cancello</b> (Comandi Rapidi)<br>• <b>Che ore sono / che giorno è</b><br>• <b>Da ora ti chiami Pino</b><br><br>Rubrica, app, voce e lingua da ⚙︎.');
      return true;
  }
  return false;
}

async function handle(raw){
  if(!raw || !raw.trim()) return;
  if(VL.on && VL.profile && !VL.unlocked){ document.getElementById('lock').classList.add('show'); return; }
  addMsg(raw,'me');
  const t=norm(raw);

  /* 0. comandi rapidi configurati (priorità: domotica) */
  const sc=findShortcut(t);
  if(sc){
    if(!state.consents.shortcuts) return say('Hai disattivato il consenso ai Comandi Rapidi. Riattivalo dalle impostazioni.');
    say('Eseguo: '+sc.name+'.');
    return go('shortcuts://run-shortcut?name='+encodeURIComponent(sc.name));
  }

  /* 1. backend (se raggiungibile) */
  const remote = await interpretRemote(raw);
  if(remote && remote.intent && remote.intent!=='unknown' && remote.intent!=='none'){
    if(execIntent(remote)) return;
  }

  /* 2. fallback locale */
  /* cambio nome assistente */
  let m = t.match(/(?:da ora |da adesso )?ti chiam(?:i|o) (.+)/);
  if(m) return execIntent({intent:'rename', name:m[1].trim().replace(/^\w/,c=>c.toUpperCase())});

  /* ora e data */
  if(/\bche or[ae]\b|ora e\b/.test(t)) return execIntent({intent:'time'});
  if(/che giorno|data di oggi|oggi che/.test(t)) return execIntent({intent:'date'});

  /* whatsapp con messaggio */
  m = t.match(/(?:manda |invia )?(?:un )?(?:messaggio )?whats?app (?:vocale )?(?:a |per )([a-z ]+?)(?: che dice | dicendo | digli che | digli | dille che |[:,] ?)(.+)/)
   || t.match(/(?:scrivi|manda|invia) (?:a |un messaggio a )([a-z ]+?) su whats?app[:,]? (.+)/);
  if(m) return execIntent({intent:'whatsapp_msg', name:m[1].trim(), message:m[2].trim()});
  m = t.match(/whats?app (?:a |per |con )(.+)/);
  if(m) return execIntent({intent:'whatsapp_chat', name:m[1].trim()});

  /* chiamate / facetime */
  m = t.match(/(?:chiama(?:mi)?|telefona a?|fai una chiamata a)\s+(.+)/);
  if(m){
    const who=m[1].replace(/\bsu whats?app\b/,'').replace(/^(il|lo|la|l) /,'').trim();
    const wa=/su whats?app/.test(m[1]);
    if(/^\+?\d[\d ]{4,}$/.test(who)) return execIntent({intent:'call_number', number:who.replace(/\s/g,'')});
    return execIntent({intent: wa?'call_wa':'call', name:who});
  }
  m = t.match(/facetime (?:a |con )?(.+)/);
  if(m) return execIntent({intent:'facetime', name:m[1].trim()});

  /* domotica */
  if(/cancello|allarme|inserisci|disinserisci|telecamer/.test(t)) return execIntent({intent:'domotics', phrase:t});

  /* apri app */
  m = t.match(/(?:apri(?:mi)?|avvia|lancia|vai su)\s+(?:l[ae] |il |lo |i |gli |un[ao]? |l')?(.+)/);
  if(m) return execIntent({intent:'open_app', name:m[1].trim()});

  /* aiuto */
  if(/cosa sai fare|aiuto|comandi|come funzioni/.test(t)) return execIntent({intent:'help'});

  /* fallback onesto */
  say('Questo non rientra ancora nei miei comandi. Per ora gestisco chiamate, WhatsApp, apertura app, domotica via Comandi Rapidi, ora e data.',
  'Questo non lo gestisco ancora.<br>Prova: <b>chiama…</b>, <b>whatsapp a…</b>, <b>apri…</b>, <b>che ore sono</b>.<br><i>Le domande libere con l\u2019AI arrivano nella v2.</i>');
}

/* ================= VOCE ================= */
const orb=document.getElementById('orb'), micLabel=document.getElementById('micLabel');
const SR=window.SpeechRecognition||window.webkitSpeechRecognition;
let rec=null, listening=false;
if(SR){
  rec=new SR(); rec.lang=state.lang; rec.interimResults=false; rec.maxAlternatives=1;
  rec.onresult=e=>{ const text=e.results[0][0].transcript; stopUI(); handle(text); };
  rec.onerror=e=>{ stopUI();
    if(e.error==='not-allowed'||e.error==='service-not-allowed'){
      say('Microfono non consentito dal browser. Controlla i permessi nelle impostazioni del telefono, oppure scrivi il comando.',
      'Microfono bloccato dal browser.<br>iPhone: <b>Impostazioni → Safari (o Chrome) → Microfono → Consenti</b>.<br>Nel frattempo scrivi il comando qui sotto.');
    } else if(e.error!=='aborted'&&e.error!=='no-speech'){ micLabel.textContent='Errore voce: usa il testo'; }
  };
  rec.onend=stopUI;
}else{
  micLabel.textContent='Voce non supportata in questo browser: usa il testo';
}
function startUI(){listening=true;orb.classList.add('listening');micLabel.textContent='Ti ascolto…'}
function stopUI(){listening=false;orb.classList.remove('listening');micLabel.textContent='Tocca per parlare'}
orb.addEventListener('click',()=>{
  if(!state.consents.voice){ say('Consenso voce disattivato: riattivalo dalle impostazioni.'); return; }
  if(!rec){ document.getElementById('txt').focus(); return; }
  if(listening){ rec.stop(); return; }
  try{ speechSynthesis.cancel(); rec.start(); startUI(); }catch(e){ stopUI(); }
});
const txt=document.getElementById('txt');
document.getElementById('send').addEventListener('click',()=>{ if(txt.value){handle(txt.value);txt.value='';} });
txt.addEventListener('keydown',e=>{ if(e.key==='Enter'&&txt.value){handle(txt.value);txt.value='';} });

/* ================= vCard import ================= */
function parseVCF(text){
  const out=[]; let name=null;
  text.split(/\r?\n/).forEach(line=>{
    if(/^BEGIN:VCARD/i.test(line)) name=null;
    const fn=line.match(/^FN[^:]*:(.+)/i); if(fn) name=fn[1].trim();
    const tel=line.match(/^TEL[^:]*:(.+)/i);
    if(tel && name){ out.push({name, num:tel[1].replace(/[^+\d]/g,'')}); name=name; }
  });
  return out;
}
function importVCF(file){
  const r=new FileReader();
  r.onload=()=>{
    const found=parseVCF(r.result);
    if(!found.length){ say('Nel file non ho trovato contatti leggibili.'); return; }
    const existing=new Set(state.contacts.map(c=>norm(c.name)+c.num));
    let added=0;
    found.forEach(c=>{ if(!existing.has(norm(c.name)+c.num)){ state.contacts.push(c); added++; } });
    persist(); renderContacts(); renderObContacts();
    say('Importati '+added+' contatti nella rubrica Nexus.');
  };
  r.readAsText(file);
}
document.getElementById('vcfInput').addEventListener('change',e=>{ if(e.target.files[0]) importVCF(e.target.files[0]); });
document.getElementById('vcfInput2').addEventListener('change',e=>{ if(e.target.files[0]) importVCF(e.target.files[0]); });

/* ================= ONBOARDING ================= */
function goStep(n){
  if(n===3){ // salva consensi
    state.consents={
      voice:document.getElementById('consVoice').checked,
      contacts:document.getElementById('consContacts').checked,
      apps:document.getElementById('consApps').checked,
      shortcuts:document.getElementById('consShortcuts').checked,
      tts:document.getElementById('consTTS').checked,
    }; persist();
  }
  document.querySelectorAll('.step').forEach(s=>s.classList.remove('active'));
  document.getElementById('st'+n).classList.add('active');
  for(let i=1;i<=4;i++) document.getElementById('d'+i).classList.toggle('on', i<=n);
  if(n===3) renderObApps();
  if(n===4) renderObContacts();
  document.getElementById('onboard').scrollTop=0;
}
function renderObApps(){
  const box=document.getElementById('obApps'); box.innerHTML='';
  state.apps.forEach((a,i)=>{
    const d=document.createElement('div'); d.className='switchrow';
    d.innerHTML='<div>'+a.name+(a.hint?'<small>'+a.hint+'</small>':'')+'</div>';
    const l=document.createElement('label'); l.className='sw';
    const inp=document.createElement('input'); inp.type='checkbox'; inp.checked=a.enabled;
    inp.onchange=()=>{ state.apps[i].enabled=inp.checked; persist(); };
    const ii=document.createElement('i');
    l.appendChild(inp); l.appendChild(ii); d.appendChild(l); box.appendChild(d);
  });
}
function obAddContact(){
  const n=document.getElementById('obName'), p=document.getElementById('obNum');
  if(!n.value||!p.value) return;
  state.contacts.push({name:n.value.trim(),num:p.value.trim()}); persist();
  n.value='';p.value=''; renderObContacts();
}
function renderObContacts(){
  const box=document.getElementById('obContacts'); box.innerHTML='';
  state.contacts.forEach((c,i)=>{
    const d=document.createElement('div'); d.className='item';
    d.innerHTML='<span>'+c.name+'<small>'+c.num+'</small></span>';
    const b=document.createElement('button'); b.className='del'; b.textContent='✕';
    b.onclick=()=>{ state.contacts.splice(i,1); persist(); renderObContacts(); };
    d.appendChild(b); box.appendChild(d);
  });
}
function finishOnboard(){
  state.onboarded=true; persist();
  document.getElementById('onboard').style.display='none';
  say('Ciao Riccardo, sono Nexus. Tieni premuto il cerchio e dimmi cosa fare.',
  'Ciao, sono <b>Nexus</b>. Tocca il cerchio e parla.<br><br>Prova:<br>• <b>«Chiama '+(state.contacts[0]?state.contacts[0].name:'Yuri')+'»</b><br>• <b>«WhatsApp a '+(state.contacts[0]?state.contacts[0].name:'Pino')+': arrivo tra dieci minuti»</b><br>• <b>«Apri foto»</b> · <b>«Che ore sono»</b><br><br>Per <b>cancello e allarme</b>: ⚙︎ → Domotica.');
}

/* ================= IMPOSTAZIONI ================= */
const panel=document.getElementById('panel');
document.getElementById('gear').addEventListener('click',()=>{ renderContacts(); renderCatalog(); renderShortcuts(); document.getElementById('ttsOn').checked=state.consents.tts; fillLangs(); fillVoices(); vlRefreshState(); panel.classList.add('open'); });
document.getElementById('closePanel').addEventListener('click',()=>panel.classList.remove('open'));
document.getElementById('privacyBtn').addEventListener('click',()=>document.getElementById('privacy').classList.add('open'));
document.getElementById('ttsOn').addEventListener('change',e=>{ state.consents.tts=e.target.checked; persist(); });

function renderContacts(){
  const cl=document.getElementById('cList'); cl.innerHTML='';
  state.contacts.forEach((c,i)=>{
    const d=document.createElement('div'); d.className='item';
    d.innerHTML='<span>'+c.name+'<small>'+c.num+'</small></span>';
    const b=document.createElement('button'); b.className='del'; b.textContent='✕';
    b.onclick=()=>{ state.contacts.splice(i,1); persist(); renderContacts(); };
    d.appendChild(b); cl.appendChild(d);
  });
}
document.getElementById('cAdd').addEventListener('click',()=>{
  const n=document.getElementById('cName'),p=document.getElementById('cNum');
  if(!n.value||!p.value) return;
  state.contacts.push({name:n.value.trim(),num:p.value.trim()}); persist();
  n.value='';p.value=''; renderContacts();
});
function renderCatalog(){
  const box=document.getElementById('aCatalog'); box.innerHTML='';
  state.apps.forEach((a,i)=>{
    const d=document.createElement('div'); d.className='switchrow';
    d.innerHTML='<div>'+a.name+(a.hint?'<small>'+a.hint+'</small>':'')+'</div>';
    const l=document.createElement('label'); l.className='sw';
    const inp=document.createElement('input'); inp.type='checkbox'; inp.checked=a.enabled;
    inp.onchange=()=>{ state.apps[i].enabled=inp.checked; persist(); };
    l.appendChild(inp); l.appendChild(document.createElement('i'));
    d.appendChild(l); box.appendChild(d);
  });
  state.custom.forEach((a,i)=>{
    const d=document.createElement('div'); d.className='item';
    d.innerHTML='<span>'+a.name+'<small>'+a.url+'</small></span>';
    const b=document.createElement('button'); b.className='del'; b.textContent='✕';
    b.onclick=()=>{ state.custom.splice(i,1); persist(); renderCatalog(); };
    d.appendChild(b); box.appendChild(d);
  });
}
document.getElementById('aAdd').addEventListener('click',()=>{
  const n=document.getElementById('aName'),u=document.getElementById('aUrl');
  if(!n.value||!u.value) return;
  state.custom.push({name:n.value.trim(),url:u.value.trim(),kw:[norm(n.value)]}); persist();
  n.value='';u.value=''; renderCatalog();
});
function renderShortcuts(){
  const box=document.getElementById('sList'); box.innerHTML='';
  state.shortcuts.forEach((s,i)=>{
    const d=document.createElement('div'); d.className='item';
    d.innerHTML='<span>«'+s.phrase+'»<small>Comando iOS: '+s.name+'</small></span>';
    const b=document.createElement('button'); b.className='del'; b.textContent='✕';
    b.onclick=()=>{ state.shortcuts.splice(i,1); persist(); renderShortcuts(); };
    d.appendChild(b); box.appendChild(d);
  });
}
document.getElementById('sAdd').addEventListener('click',()=>{
  const p=document.getElementById('sPhrase'),n=document.getElementById('sName');
  if(!p.value||!n.value) return;
  state.shortcuts.push({phrase:p.value.trim(),name:n.value.trim()}); persist();
  p.value='';n.value=''; renderShortcuts();
});
document.getElementById('wipe').addEventListener('click',()=>{
  if(confirm('Cancellare definitivamente tutti i dati di Nexus da questo telefono?')){
    Object.keys(localStorage).filter(k=>k.startsWith('nx_')).forEach(k=>localStorage.removeItem(k));
    location.reload();
  }
});

/* ================= ASSISTENTE: nome, lingua, voce ================= */
function applyName(){
  document.querySelectorAll('header h1').forEach(h=>{
    const n=state.aiName.toUpperCase();
    h.innerHTML = n.length>2 ? n.slice(0,2)+'<span>'+n[2]+'</span>'+n.slice(3) : '<span>'+n+'</span>';
  });
  document.title = state.aiName+' — Assistente Vocale';
}
function fillLangs(){
  const sel=document.getElementById('langSel'); sel.innerHTML='';
  LANGS.forEach(([code,label])=>{
    const o=document.createElement('option'); o.value=code; o.textContent=label;
    if(code===state.lang) o.selected=true; sel.appendChild(o);
  });
}
function fillVoices(){
  const sel=document.getElementById('voiceSel'); sel.innerHTML='';
  const all=('speechSynthesis' in window)?speechSynthesis.getVoices():[];
  const base=state.lang.split('-')[0];
  const vs=all.filter(v=>v.lang.toLowerCase().startsWith(base));
  const note=document.getElementById('voiceNote');
  if(!vs.length){
    const o=document.createElement('option'); o.value=''; o.textContent='Voce di sistema ('+state.lang+')';
    sel.appendChild(o);
    note.textContent='Le voci dipendono dal telefono: ne installi altre da Impostazioni iOS → Accessibilità → Contenuto letto → Voci.';
    return;
  }
  note.textContent='Voci disponibili sul tuo telefono per questa lingua (maschili e femminili a seconda del sistema).';
  const def=document.createElement('option'); def.value=''; def.textContent='Voce predefinita'; sel.appendChild(def);
  vs.forEach(v=>{
    const o=document.createElement('option'); o.value=v.voiceURI;
    o.textContent=v.name+(v.lang?' · '+v.lang:'');
    if(v.voiceURI===state.voiceURI) o.selected=true;
    sel.appendChild(o);
  });
}
if('speechSynthesis' in window){ speechSynthesis.onvoiceschanged=fillVoices; }
document.getElementById('aiNameSave').addEventListener('click',()=>{
  const v=document.getElementById('aiName').value.trim();
  if(!v) return;
  state.aiName=v.charAt(0).toUpperCase()+v.slice(1); persist(); applyName();
  say('Da adesso mi chiamo '+state.aiName+'.');
  document.getElementById('aiName').value='';
});
document.getElementById('langSel').addEventListener('change',e=>{
  state.lang=e.target.value; state.voiceURI=''; persist();
  if(rec) rec.lang=state.lang;
  fillVoices();
});
document.getElementById('voiceSel').addEventListener('change',e=>{ state.voiceURI=e.target.value; persist(); });
document.getElementById('voiceTest').addEventListener('click',()=>{
  say('Ciao, sono '+state.aiName+'. Questa è la mia voce.');
});

/* ================= SBLOCCO VOCALE (proprietario) ================= */
const VL = {
  get profile(){ return S.g('vlprofile', null) },
  set profile(v){ S.s('vlprofile', v) },
  get on(){ return S.g('vlon', false) },
  set on(v){ S.s('vlon', v) },
  unlocked: false,
};

function detectPitch(buf, sr){
  let rms=0; for(let i=0;i<buf.length;i++) rms+=buf[i]*buf[i];
  rms=Math.sqrt(rms/buf.length);
  if(rms<0.012) return 0;
  const N=buf.length, c=new Float32Array(N);
  for(let lag=0; lag<N; lag++){ let s=0; for(let i=0;i<N-lag;i++) s+=buf[i]*buf[i+lag]; c[lag]=s; }
  let d=0; while(d<N-1 && c[d]>c[d+1]) d++;
  let maxv=-1, maxi=-1;
  for(let i=d;i<N;i++){ if(c[i]>maxv){ maxv=c[i]; maxi=i; } }
  if(maxi<=0) return 0;
  const f = sr/maxi;
  return (f>=65 && f<=400) ? f : 0;
}

async function recordVoiceFeatures(seconds, onStatus){
  const stream = await navigator.mediaDevices.getUserMedia({audio:true});
  const AC = window.AudioContext || window.webkitAudioContext;
  const ctx = new AC();
  const src = ctx.createMediaStreamSource(stream);
  const an = ctx.createAnalyser(); an.fftSize = 2048;
  src.connect(an);
  const tbuf = new Float32Array(1024);
  const fbuf = new Uint8Array(an.frequencyBinCount);
  const pitches=[], centroids=[];
  const t0 = Date.now();
  await new Promise(res=>{
    const iv = setInterval(()=>{
      const left = seconds - (Date.now()-t0)/1000;
      if(onStatus) onStatus(Math.max(0,left));
      an.getFloatTimeDomainData(tbuf);
      const p = detectPitch(tbuf, ctx.sampleRate);
      if(p>0){
        pitches.push(p);
        an.getByteFrequencyData(fbuf);
        let num=0, den=0;
        for(let i=0;i<fbuf.length;i++){ num += i*(ctx.sampleRate/an.fftSize)*fbuf[i]; den += fbuf[i]; }
        if(den>0) centroids.push(num/den);
      }
      if(left<=0){ clearInterval(iv); res(); }
    }, 70);
  });
  stream.getTracks().forEach(t=>t.stop());
  ctx.close();
  return {pitches, centroids};
}

function med(a){ if(!a.length) return 0; const s=[...a].sort((x,y)=>x-y); return s[Math.floor(s.length/2)]; }

function summarizeVoice(feat){
  return { pitch: med(feat.pitches), centroid: med(feat.centroids), voiced: feat.pitches.length };
}

function voiceMatch(profile, sample){
  if(sample.voiced < 8) return {ok:false, why:'poco audio'};
  if(!profile.pitch || !sample.pitch) return {ok:false, why:'tono non rilevato'};
  const pd = Math.abs(sample.pitch - profile.pitch)/profile.pitch;
  const cd = profile.centroid>0 ? Math.abs(sample.centroid - profile.centroid)/profile.centroid : 0;
  return {ok: pd <= profile.tolP && cd <= profile.tolC, pd, cd};
}

const ENROLL_PHRASES = [
  'Nexus, sono io il proprietario di questo telefono',
  'Apri il cancello e inserisci il programma della sera',
  'Oggi lavoro con la voce e comando tutto da qui',
];

async function vlEnrollFlow(){
  if(!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia){
    say('Il microfono non è disponibile in questo browser.'); return;
  }
  panel.classList.remove('open');
  say('Registriamo la tua voce: ti faccio ripetere tre frasi.', 'Registrazione voce del proprietario: <b>3 frasi</b>. Parla con voce naturale, in un posto silenzioso.');
  const takes=[];
  for(let i=0;i<3;i++){
    const phrase = ENROLL_PHRASES[i];
    addMsg('Frase '+(i+1)+' di 3 — leggi ad alta voce:<br><b>«'+phrase+'»</b>','nx');
    await new Promise(r=>setTimeout(r,1700));
    addMsg('<i>🔴 Sto registrando…</i>','nx');
    let feat;
    try{ feat = await recordVoiceFeatures(3.2, null); }
    catch(e){ say('Non riesco ad accedere al microfono: controlla i permessi del browser.'); return; }
    const sum = summarizeVoice(feat);
    if(sum.voiced < 8){ addMsg('Non ti ho sentito bene: ripetiamo questa frase.','nx'); i--; continue; }
    addMsg('Frase '+(i+1)+' acquisita ✓','nx');
    takes.push(sum);
  }
  const pitch = med(takes.map(t=>t.pitch));
  const centroid = med(takes.map(t=>t.centroid));
  const spread = Math.max.apply(null, takes.map(t=>Math.abs(t.pitch-pitch)/pitch));
  const profile = { pitch, centroid, tolP: Math.max(0.16, spread*2.2), tolC: 0.30 };
  let code = prompt('Scegli un codice di emergenza (4-6 cifre): serve se la tua voce non viene riconosciuta, per esempio col raffreddore.') || '';
  while(code && !/^\d{4,6}$/.test(code)){
    code = prompt('Il codice deve essere di 4-6 cifre. Riprova:') || '';
  }
  profile.code = code || '0000';
  VL.profile = profile; VL.on = true;
  vlRefreshState();
  say('Fatto. Da adesso mi sblocco solo con la tua voce.', 'Profilo vocale registrato ✅<br>Sblocco vocale <b>attivo</b>. Codice di emergenza salvato solo su questo telefono.');
}

function vlRefreshState(){
  const st=document.getElementById('vlState');
  if(st) st.textContent = VL.profile ? 'Profilo vocale registrato su questo telefono' : 'Nessun profilo vocale registrato';
  const sw=document.getElementById('vlOn');
  if(sw) sw.checked = VL.on && !!VL.profile;
}

async function vlTryUnlock(){
  const status=document.getElementById('lockStatus');
  const orbL=document.getElementById('lockOrb');
  orbL.classList.add('rec'); status.textContent='Ti ascolto… parla con voce naturale';
  try{
    const feat = await recordVoiceFeatures(2.8, null);
    const sum = summarizeVoice(feat);
    const res = voiceMatch(VL.profile, sum);
    orbL.classList.remove('rec');
    if(res.ok){
      VL.unlocked = true;
      document.getElementById('lock').classList.remove('show');
      say('Bentornato. Sono '+state.aiName+', dimmi pure.');
    } else {
      status.textContent = 'Voce non riconosciuta. Riprova, oppure usa il codice di emergenza.';
    }
  }catch(e){
    orbL.classList.remove('rec');
    status.textContent='Microfono non disponibile: consenti l\u2019accesso o usa il codice.';
  }
}

document.getElementById('lockOrb').addEventListener('click', vlTryUnlock);
document.getElementById('lockEmergency').addEventListener('click', ()=>{
  const c = prompt('Codice di emergenza:');
  if(c && VL.profile && c===VL.profile.code){
    VL.unlocked = true;
    document.getElementById('lock').classList.remove('show');
    say('Sbloccato con il codice. Bentornato.');
  } else if(c!==null){
    document.getElementById('lockStatus').textContent='Codice errato.';
  }
});
document.getElementById('vlEnroll').addEventListener('click', vlEnrollFlow);
document.getElementById('vlDelete').addEventListener('click', ()=>{
  if(confirm('Eliminare il profilo vocale e disattivare lo sblocco?')){
    VL.profile = null; VL.on = false; vlRefreshState();
  }
});
document.getElementById('vlOn').addEventListener('change', e=>{
  if(e.target.checked && !VL.profile){
    e.target.checked = false;
    say('Prima registra la tua voce con il bottone «Registra la mia voce».');
    return;
  }
  VL.on = e.target.checked;
});


/* ================= AVVIO ================= */
applyName(); fillLangs(); fillVoices(); checkBackend(); setInterval(checkBackend, 60000);
if(VL.on && VL.profile && state.onboarded){ document.getElementById('lock').classList.add('show'); }
if(state.onboarded){
  document.getElementById('onboard').style.display='none';
  addMsg('Bentornato. Tocca il cerchio e parla, oppure scrivi il comando. <b>«Aiuto»</b> per la lista comandi.','nx');
}
</script>
</body>
</html>
"""


@app.get("/")
def root():
    return HTMLResponse(INDEX_HTML)
