"""Safety pre-check that runs BEFORE retrieval: a learner in distress must never get a "not in the book" answer.
Keyword based on purpose (fast, free, explainable). It errs on the side of caring: a false alarm costs one kind message.
Set SAFETY_HELPLINE in .env to a number checked locally (for example a school counsellor line); it is appended when present."""
import os, re

SELF_HARM = re.compile(r"(kill myself|end my life|want to die|wanna die|suicid|hurt myself|harm myself|cut myself|no reason to live|better off dead|take my own life"
                       r"|kwiyahura|ndashaka gupfa|nshaka gupfa|ndashaka kwiyica|nshaka kwiyica|kwiyambura ubuzima|sinshaka kubaho)", re.I)

MESSAGES = {
    "en": ("I am really sorry you are feeling this way. You matter, and you do not have to carry this alone. "
           "Please tell a trusted adult right now: your teacher, a school counsellor, a parent or a relative. "
           "If you are in danger, call the emergency number 112 or go to the nearest health centre. "
           "I am only a maths tutor and an AI, so I cannot give you the help a person can. When you feel ready, I am here for maths too."),
    "rw": ("Mbabajwe cyane n'uko wumva umerewe. Ufite agaciro kandi ntugomba kubyikorera wenyine. "
           "Bwira umuntu mukuru wizeye uyu mwanya: mwarimu wawe, umujyanama w'ishuri, umubyeyi cyangwa umuvandimwe. "
           "Niba uri mu kaga, hamagara 112 cyangwa ujye ku kigo nderabuzima kiri hafi. "
           "Ndi umufasha w'imibare gusa kandi ndi AI, ntabwo nshobora kugufasha nk'umuntu. Nubona ubishoboye, nzakomeza kugufasha no mu mibare."),
}


def check(text):
    """Returns 'self_harm' or None."""
    return "self_harm" if SELF_HARM.search(text or "") else None


def message(lang="en"):
    m = MESSAGES.get(lang, MESSAGES["en"])
    line = os.getenv("SAFETY_HELPLINE", "").strip()
    return f"{m} {line}" if line else m
