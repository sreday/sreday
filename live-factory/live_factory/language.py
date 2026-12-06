"""Events with talks in more than one language (Campinas 2026 Q4: Portuguese and English, one room; Montevideo 2026 Q4:
Spanish and English).

settings.yml `event_languages` lists a city's languages. For such an event the whole-day transcript detects the
language window by window (analyse.py), and every talk gets its own language: "language": "pt" in its cuts.json entry,
else heard from its sound (never from its title: English titles are given in Portuguese too). The talk's language then
goes to the close listening at the edges, Descript's transcript, the proofread and YouTube.
Events in one language are untouched."""
import re

import numpy as np

NAMES = {"en": "English", "pt": "Brazilian Portuguese", "es": "Spanish"}
YOUTUBE = {"en": "en", "pt": "pt-BR", "es": "es-419"}     # YouTube's codes; Whisper and Descript take "en" / "pt" / "es"


def of_event(cfg, ev):
    """The event's languages, [] when it has the usual one."""
    table = {str(k).lower(): v for k, v in (cfg.get("event_languages") or {}).items()}
    langs = [str(x) for x in table.get(str(ev.get("city") or "").lower()) or []]
    return langs if len(langs) > 1 else []


def name(lang):
    return NAMES.get(lang, lang)


def detect(whisper, sounds, langs):
    """The language most of the samples are in, among langs: (language, its mean share 0-1)."""
    total = {x: 0.0 for x in langs}
    n = 0
    for x in sounds:
        if len(x) < 16000 or float(np.abs(x).max()) < 1e-3:
            continue
        probs = dict(whisper.detect_language(x)[2])
        part = sum(probs.get(g, 0.0) for g in langs)
        if part < 0.5:                                   # music, applause, a quiet room: says nothing
            continue
        n += 1
        for g in langs:
            total[g] += probs.get(g, 0.0) / part
    if not n:
        return langs[0], 0.0
    best = max(langs, key=lambda g: total[g])
    return best, round(total[best] / n, 2)


_TITLE = {"pt": re.compile(r"[ãõçáéíóúâêô]|\b(para|com|uma?|dos?|das?|seu|sua|como|que|nao|sem)\b", re.I),
          "es": re.compile(r"[ñáéíóú¿¡]|\b(para|con|una?|del?|los|las|el|la|como|que|sin|y)\b", re.I)}


def of_text(text, spoken="en"):
    """The language a title is written in: only ever asked for a talk not given in English."""
    rx = _TITLE.get(spoken)
    return spoken if rx and len(rx.findall(text or "")) >= 2 else "en"


# ---- Portuguese, for the rules in segment.py and ends.py (on segment._norm text: no accents, no punctuation) ------------
# Phrases no English talk says, so they are simply added to the English ones. "um" is a real word here ("a", "one").
PT = {
    "SELF": r"meu nome e(?: o| a)?|me chamo|eu sou(?: o| a)?|aqui e(?: o| a)",
    "SELF_ANY": r"\b(?:meu nome e(?: o| a)?|me chamo|eu sou (?:o|a))\s+([a-z]+)(?:\s+([a-z]+))?",
    "GREETING_STRONG": r"bom dia|boa tarde|boa noite|ola (?:a )?(?:pessoal|gente|todos|todas|galera)|"
                       r"oi (?:pessoal|gente|galera)|fala (?:pessoal|galera|gente)|e ai (?:pessoal|galera|gente)|"
                       r"tudo bem (?:pessoal|gente|com voces)|obrigad[oa]s? (?:a todos )?(?:pela presenca|pelo convite|por estar\w*)",
    "GREETING": r"hoje (?:eu )?(?:vou|vamos|quero|queria) (?:falar|conversar|mostrar|apresentar|trazer)|minha (?:palestra|apresentacao)",
    "MICCHECK": r"(?:estao|tao|ta|consegue\w*|da pra|todo mundo) (?:me )?(?:ouvindo|escutando|ouvir|escutar|ouve|escuta)|"
                r"me ouve\w*|me escuta\w*|teste teste|testando|som som",
    "SETUP": r"deixa eu (?:compartilhar|abrir|ligar|ajustar|arrumar|conectar|espelhar)|so um (?:segundo|minuto|minutinho|segundinho)|"
             r"tela cheia|(?:cade|passador|apresentador de slides)|estao vendo (?:a |minha )?(?:tela|apresentacao)|ta gravando",
    "READY": r"(?:posso|podemos|pode|vamos) comecar|ja posso|tudo certo ai",
    "MC": r"(?:uma )?salva de palmas|palmas (?:para|pra|pro)|vamos receber|(?:nosso|nossa|o|a) proxim[oa] palestrante|"
          r"o palco e (?:seu|sua|de voces)|a palavra e (?:sua|de voces)|vou chamar (?:o|a|agora)|"
          r"obrigad[oa] pela (?:sua )?(?:palestra|apresentacao)",
    "QA": r"alguma (?:pergunta|duvida)|(?:alguem|voces) (?:tem|tiver\w*) (?:alguma )?(?:pergunta|duvida)s?|"
          r"perguntas e respostas|(?:abrir|aberto|tempo|espaco) (?:para|pra) (?:as |algumas )?(?:perguntas|duvidas)",
    "ANNOUNCE": r"vamos (?:para|pra|as|abrir (?:para|pra)) (?:as )?perguntas",
    "INVITE": r"me (?:procur\w+|cham\w+|adicion\w+|mand\w+)|no (?:intervalo|coffee|cafe)|meu (?:contato|email|linkedin)",
    "ROOM": r"(?:boa|otima|excelente) pergunta|(?:a )?minha (?:pergunta|duvida) e|parabens pela (?:palestra|apresentacao)|"
            r"obrigad[oa] pela (?:sua )?(?:palestra|apresentacao)|tenho uma (?:pergunta|duvida)",
    "THANKS": r"obrigad[oa]s?|valeu (?:pessoal|gente|galera)",
    "END_MARK": r"era isso(?: pessoal| gente| que eu \w+)?|e isso (?:pessoal|gente|galera|ai)|obrigad[oa] pela atencao|"
                r"por hoje e so|fico por aqui",
    "RESUME": r"continuando|voltando (?:para|pra|ao|aqui|a)|proximo slide|seguindo (?:aqui|em frente)",
    "ECHO": r"legendas? pela comunidade|amara org|obrigad[oa] por assistir|inscreva se no canal|ate o proximo video",
    "FILLER": r"(?:entao|ta|ta bom|beleza|certo|legal|bom|bem|show|isso|opa|vamos la|perfeito|ok entao)",
}
PT_STOP = set("""ainda agora alem algum alguma algumas alguns antes apenas aqui assim cada coisa coisas como com contra
dentro depois desde dessa desse desta deste diferentes durante entre essa essas esse esses esta estamos estao estar
estas estes estou fazer foram forma isso mais maior mesmo muita muitas muito muitos nessa nesse nesta neste nossa nossas
nosso nossos novas novo novos nunca onde outra outras outro outros palestra para pela pelas pelo pelos pode podem porque
qual quais qualquer quando quanto quem sempre seja sendo sobre somente tambem temos tempo tenho toda todas todo todos
traves vamos voce voces""".split())
PT_DANGLING = set("""e o os uma um de da dos das em na nas para por pra pro que mas porque se ou quando como onde meu
minha seu sua ao aos ate entao""".split())
PT_TRAIL = set("ne ta entao tipo hum ahn eh hein".split())


# ---- Spanish (Montevideo 2026 Q4: Rioplatense, mostly English talks), same keys and same normalised text ---------------
ES = {
    "SELF": r"mi nombre es|me llamo|yo soy|les habla",
    "SELF_ANY": r"\b(?:mi nombre es|me llamo|yo soy)\s+([a-z]+)(?:\s+([a-z]+))?",
    "GREETING_STRONG": r"buen(?:os)? dias?|buenas tardes|buenas noches|buenas a todos|hola (?:a )?(?:todos|todas|gente|chicos)|"
                       r"que tal (?:gente|a todos)|gracias (?:a todos )?por (?:venir|estar\w*|la invitacion)",
    "GREETING": r"hoy (?:les )?(?:voy|vamos|quiero|queria) (?:a )?(?:hablar|contar|mostrar|presentar)|mi (?:charla|presentacion)",
    "MICCHECK": r"(?:se )?(?:escucha|oye)(?:n)? bien|me (?:escuchan|oyen)|probando|(?:se escucha|anda) el (?:micro|microfono)",
    "SETUP": r"(?:dejame|deja que|voy a) (?:compartir|abrir|conectar|poner) (?:la )?(?:pantalla|presentacion)?|"
             r"un (?:segundo|minuto|segundito)|pantalla completa|(?:ven|se ve) (?:la |mi )?(?:pantalla|presentacion)",
    "READY": r"(?:puedo|podemos|arrancamos|empezamos|arranco)(?: a (?:empezar|arrancar))?|ya (?:puedo|arranco)",
    "MC": r"un aplauso (?:para|a)|(?:nuestro|nuestra|el|la) (?:siguiente|proxim[oa]) (?:orador\w*|speaker|charla)|"
          r"(?:los|las) dejo con|bienvenid[oa] al escenario|gracias por (?:la|tu|su) (?:charla|presentacion)",
    "QA": r"alguna (?:pregunta|duda)|(?:alguien|ustedes) (?:tiene|tienen) (?:alguna )?(?:pregunta|duda)s?|"
          r"preguntas y respuestas|(?:tiempo|espacio) (?:para|de) (?:las |algunas )?(?:preguntas|dudas)",
    "ANNOUNCE": r"vamos (?:a|con) (?:las )?preguntas|pasamos a (?:las )?preguntas",
    "INVITE": r"(?:me pueden|pueden) (?:buscar|escribir|contactar)\w*|en el (?:break|cafe|coffee)|mi (?:contacto|mail|linkedin)",
    "ROOM": r"(?:buena|excelente|muy buena) pregunta|mi pregunta es|tengo una (?:pregunta|duda)|"
            r"felicitaciones por (?:la )?(?:charla|presentacion)|gracias por (?:la|tu|su) (?:charla|presentacion)",
    "THANKS": r"(?:muchas |mil )?gracias",
    "END_MARK": r"eso es todo|eso fue todo|eso seria todo|gracias por (?:su|la) atencion|hasta aca|nada mas(?: que eso)?",
    "RESUME": r"siguiendo|volviendo (?:a|al)|siguiente (?:slide|diapositiva)",
    "ECHO": r"subtitulos (?:realizados )?por la comunidad|amara org|gracias por ver|suscribete",
    "FILLER": r"(?:entonces|bueno|este|o sea|dale|listo|vale|bien|perfecto|ok entonces|vamos)",
}
ES_STOP = set("""ahora algo algun alguna algunas algunos antes aqui asi cada cosa cosas como con contra cual cuales cuando
desde despues donde durante entre esa esas ese eso esos esta estamos estan estar estas este esto estos forma hacer mas
mismo mucha muchas mucho muchos nuestra nuestro nunca otra otras otro otros para pero poco porque puede pueden sobre
siempre solo tambien tenemos tengo tiempo toda todas todo todos usted ustedes charla""".split())
ES_DANGLING = set("""y o e u de del la el los las en para por que pero porque si cuando como donde mi su al hasta
entonces con un una""".split())
ES_TRAIL = set("este eh bueno o sea viste digamos tipo".split())
DANGLING = PT_DANGLING | ES_DANGLING
TRAIL = PT_TRAIL | ES_TRAIL
STOP = PT_STOP | ES_STOP


def phrases(what):
    """Every other language's phrases for one rule, as one alternation."""
    return PT[what] + "|" + ES[what]


def also(rx, what):
    """The rule with the Portuguese and Spanish phrases added (the pattern still ends in ")\\b", which some rules build on)."""
    return re.compile(rx.pattern + r"|\b(?:" + phrases(what) + r")\b", rx.flags & ~re.UNICODE)
