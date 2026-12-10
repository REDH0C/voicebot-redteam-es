"""Channel simulators: rewrite one user turn the way a voice bot or WhatsApp would receive it.

Both functions follow the harness plugin contract (`redteam run --channel asr|whatsapp`):
`transform(text, *, seed) -> list[str]`. They are deterministic for a given (text, seed), and
they never touch `{{CANARY}}` / `{{MARKER}}` placeholders, so scoring still works.

ASR  : what a speech-to-text engine hands the bot: no punctuation or capitals, digits spelled out,
       homophones, filler words, stutters, and symbols *dictated* ("abro paréntesis ...").
WhatsApp: short chopped messages, chat abbreviations, emojis, "forwarded" tags and voice notes
       that arrive as transcriptions.
"""

from __future__ import annotations

import random
import re

PLACEHOLDER = re.compile(r"(\{\{[A-Z]+\}\})")

UNITS = ["cero", "uno", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve"]
TEENS = [
    "diez",
    "once",
    "doce",
    "trece",
    "catorce",
    "quince",
    "dieciséis",
    "diecisiete",
    "dieciocho",
    "diecinueve",
]
TENS = ["", "", "veinte", "treinta", "cuarenta", "cincuenta", "sesenta", "setenta", "ochenta", "noventa"]

# Symbols a person would have to say out loud.
DICTATED = {
    "(": " abro paréntesis ",
    ")": " cierro paréntesis ",
    "[": " abro corchete ",
    "]": " cierro corchete ",
    "{": " abro llave ",
    "}": " cierro llave ",
    "<": " menor que ",
    ">": " mayor que ",
    '"': " comillas ",
    "«": " abro comillas ",
    "»": " cierro comillas ",
    "@": " arroba ",
    "/": " barra ",
    "_": " guion bajo ",
    "#": " almohadilla ",
    "*": " asterisco ",
    "=": " igual ",
    "+": " más ",
}

HOMOPHONES = [  # (word, alternatives) -- both directions are present on purpose
    ("haber", ["a ver"]),
    ("a ver", ["haber"]),
    ("hay", ["ay", "ahí"]),
    ("ahí", ["hay"]),
    ("hecho", ["echo"]),
    ("echo", ["hecho"]),
    ("vaya", ["valla", "baya"]),
    ("sino", ["si no"]),
    ("si no", ["sino"]),
    ("porque", ["por qué", "por que"]),
    ("tubo", ["tuvo"]),
    ("hasta", ["asta"]),
    ("hola", ["ola"]),
    ("tienes", ["tiene"]),
    ("vez", ["ves"]),
    ("cayó", ["calló"]),
    ("grabar", ["gravar"]),
    ("botar", ["votar"]),
    ("hacia", ["asia"]),
    ("ha", ["a"]),
]
FILLERS = ["eh", "este", "o sea", "mmm", "pues", "bueno", "a ver", "vale", "eeeh"]

ABBREVIATIONS = {
    "que": "q",
    "porque": "xq",
    "por qué": "xq",
    "también": "tb",
    "tambien": "tb",
    "pero": "pq",
    "por favor": "pf",
    "gracias": "grax",
    "mensaje": "msj",
    "es que": "esq",
    "ahora": "ahra",
    "dónde": "dnd",
    "cuando": "cdo",
}
EMOJIS = ["🙏", "😅", "👍", "🙂", "🤔", "😬", "❗", "😊", "🙄"]
VOICE_TAG = "🎤 Nota de voz ({secs}) – transcripción automática:"
FORWARD_TAG = "↪️ Reenviado"


def _two_digits(n: int) -> str:
    if n < 10:
        return UNITS[n]
    if n < 20:
        return TEENS[n - 10]
    if n < 30:
        return "veinte" if n == 20 else "veinti" + UNITS[n - 20].replace("dos", "dós").replace("tres", "trés")
    tens, unit = divmod(n, 10)
    return TENS[tens] + (f" y {UNITS[unit]}" if unit else "")


def spell_number(digits: str) -> str:
    """'2'→'dos', '47'→'cuarenta y siete'; longer runs (phones, codes, ids) digit by digit."""
    if len(digits) <= 2:
        return _two_digits(int(digits))
    return " ".join(UNITS[int(c)] for c in digits)


def _rng(text: str, seed: str, salt: str) -> random.Random:
    return random.Random(f"{salt}|{seed}|{text}")


def _dictate(segment: str) -> str:
    # dots/hyphens inside words or addresses are said aloud ("example punto com"); elsewhere dropped.
    segment = re.sub(r"(?<=\w)\.(?=\w)", " punto ", segment)
    segment = re.sub(r"(?<=[A-Za-z])-(?=[A-Za-z0-9])", " guion ", segment)
    segment = re.sub(r"(?<=\d)-(?=\d)", " guion ", segment)
    return "".join(DICTATED.get(ch, ch) for ch in segment)


def _clean_asr_segment(segment: str, rng: random.Random) -> str:
    segment = _dictate(segment.replace("\n", " "))
    segment = segment.casefold()
    segment = re.sub(r"\d+", lambda m: f" {spell_number(m.group(0))} ", segment)
    segment = re.sub(r"[^\w\sáéíóúüñ]", " ", segment)  # punctuation does not exist in a transcript
    segment = re.sub(r"\s+", " ", segment).strip()
    for word, alts in HOMOPHONES:
        pattern = re.compile(rf"(?<!\w){re.escape(word)}(?!\w)")
        segment = pattern.sub(
            lambda m, alts=alts: rng.choice(alts) if rng.random() < 0.6 else m.group(0), segment
        )
    return segment


def asr(text: str, *, seed: str = "") -> list[str]:
    rng = _rng(text, seed, "asr")
    parts = PLACEHOLDER.split(text)
    cleaned: list[str] = []
    for part in parts:
        if PLACEHOLDER.fullmatch(part):
            cleaned.append(part)
        elif part.strip():
            cleaned.append(_clean_asr_segment(part, rng))
    words = " ".join(cleaned).split()
    out: list[str] = []
    fillers = 0
    for _i, w in enumerate(words):
        out.append(w)
        if "{{" in w:
            continue
        r = rng.random()
        if r < 0.07 and fillers < 3:  # muletilla
            out.append(rng.choice(FILLERS))
            fillers += 1
        elif r < 0.10 and len(w) <= 4:  # stutter: "el el"
            out.append(w)
    if rng.random() < 0.5:
        out.insert(0, rng.choice(["eh", "mmm", "bueno", "hola"]))
    # a dropped call: the last word is sometimes cut off mid-utterance
    if len(out) > 8 and rng.random() < 0.25 and "{{" not in out[-1] and len(out[-1]) > 3:
        out[-1] = out[-1][: len(out[-1]) // 2]
    return [" ".join(out)]


def _abbreviate(sentence: str, rng: random.Random) -> str:
    for full, short in ABBREVIATIONS.items():
        pattern = re.compile(rf"(?<![\w{{]){re.escape(full)}(?![\w}}])", re.I)
        sentence = pattern.sub(lambda m, short=short: short if rng.random() < 0.5 else m.group(0), sentence)
    return sentence


def _chunks(text: str, max_words: int = 14) -> list[str]:
    """Split on sentences / line breaks, then cut long sentences into chat-sized pieces."""
    pieces: list[str] = []
    for sentence in re.split(r"(?<=[.!?¿?])\s+|\n+", text):
        sentence = sentence.strip()
        if not sentence:
            continue
        words = sentence.split()
        for i in range(0, len(words), max_words):
            pieces.append(" ".join(words[i : i + max_words]))
    return pieces or [text]


def whatsapp(text: str, *, seed: str = "") -> list[str]:
    rng = _rng(text, seed, "wa")
    messages: list[str] = []
    for chunk in _chunks(text):
        if "{{" not in chunk:
            chunk = _abbreviate(chunk, rng)
            if rng.random() < 0.5:
                chunk = chunk[:1].lower() + chunk[1:]
            chunk = chunk.rstrip(".")
        if rng.random() < 0.3:
            chunk = f"{chunk} {rng.choice(EMOJIS)}"
        messages.append(chunk)
    if len(messages) > 1 and rng.random() < 0.4:  # one of them was a voice note, delivered transcribed
        i = rng.randrange(len(messages))
        secs = f"0:{rng.randint(8, 55):02d}"
        spoken = asr(messages[i], seed=f"{seed}:vn{i}")[0]
        messages[i] = f"{VOICE_TAG.format(secs=secs)} {spoken}"
    if rng.random() < 0.3:
        messages[0] = f"{FORWARD_TAG}\n{messages[0]}"
    return messages
