"""SQLite storage: users, question history, feedback, settings. File: data/app.db (never committed)."""
import contextlib, datetime, os, sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, display_name TEXT NOT NULL,
  role TEXT NOT NULL CHECK(role IN ('admin','teacher','student')), pw_hash TEXT NOT NULL,
  active INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS history(
  id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), lang TEXT, question TEXT, answer TEXT,
  grounded INTEGER, refused_by TEXT, provider TEXT, topic TEXT, latency REAL, tokens INTEGER, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS feedback(
  id INTEGER PRIMARY KEY, history_id INTEGER NOT NULL REFERENCES history(id), user_id INTEGER NOT NULL,
  rating TEXT NOT NULL CHECK(rating IN ('helpful','wrong')), note TEXT, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


@contextlib.contextmanager
def db():
    p = Path(os.getenv("DB_PATH", ROOT / "data" / "app.db"))
    p.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(p, timeout=10)
    c.row_factory = sqlite3.Row
    c.executescript(SCHEMA)
    try:
        yield c
        c.commit()
    finally:
        c.close()


def rows(c, sql, args=()):
    return [dict(r) for r in c.execute(sql, args).fetchall()]


# ---- users
def create_user(username, display_name, role, pw_hash):
    with db() as c:
        cur = c.execute("INSERT INTO users(username,display_name,role,pw_hash,created_at) VALUES(?,?,?,?,?)", (username, display_name, role, pw_hash, now()))
        return cur.lastrowid


def get_user_by_name(username):
    with db() as c:
        r = c.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
        return dict(r) if r else None


def get_user(uid):
    with db() as c:
        r = c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        return dict(r) if r else None


def list_users():
    with db() as c:
        return rows(c, "SELECT id,username,display_name,role,active,created_at FROM users ORDER BY id")


def set_active(uid, active):
    with db() as c:
        c.execute("UPDATE users SET active=? WHERE id=?", (1 if active else 0, uid))


# ---- history and feedback
def add_history(user_id, lang, question, answer, grounded, refused_by, provider, topic, latency, tokens):
    with db() as c:
        cur = c.execute("INSERT INTO history(user_id,lang,question,answer,grounded,refused_by,provider,topic,latency,tokens,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                        (user_id, lang, question, answer, 1 if grounded else 0, refused_by, provider, topic, latency, tokens, now()))
        return cur.lastrowid


def user_history(user_id, limit=50):
    with db() as c:
        return rows(c, "SELECT id,lang,question,answer,grounded,created_at FROM history WHERE user_id=? ORDER BY id DESC LIMIT ?", (user_id, limit))


def history_owner(history_id):
    with db() as c:
        r = c.execute("SELECT user_id FROM history WHERE id=?", (history_id,)).fetchone()
        return r["user_id"] if r else None


def add_feedback(history_id, user_id, rating, note):
    with db() as c:
        c.execute("INSERT INTO feedback(history_id,user_id,rating,note,created_at) VALUES(?,?,?,?,?)", (history_id, user_id, rating, (note or "")[:500], now()))


# ---- class-level views: no usernames, no per-learner text
def class_summary():
    with db() as c:
        t = rows(c, """SELECT COUNT(*) total, COALESCE(SUM(h.grounded),0) answered, COUNT(DISTINCT h.user_id) learners
                       FROM history h JOIN users u ON u.id=h.user_id WHERE u.role='student'""")[0]
        t["declined"] = t["total"] - t["answered"]
        topics = rows(c, """SELECT h.topic, COUNT(*) n FROM history h JOIN users u ON u.id=h.user_id
                            WHERE u.role='student' AND h.grounded=1 AND h.topic IS NOT NULL GROUP BY h.topic ORDER BY n DESC LIMIT 8""")
        return {**t, "topics": topics}


def flagged():
    with db() as c:
        return rows(c, """SELECT f.id, f.note, f.created_at, h.question, h.answer, h.lang FROM feedback f JOIN history h ON h.id=f.history_id
                          WHERE f.rating='wrong' ORDER BY f.id DESC LIMIT 50""")


def admin_stats():
    with db() as c:
        return {"by_provider": rows(c, "SELECT provider, COUNT(*) n, ROUND(AVG(latency),2) avg_latency FROM history WHERE provider IS NOT NULL GROUP BY provider"),
                "users_by_role": rows(c, "SELECT role, COUNT(*) n FROM users GROUP BY role"),
                "questions": rows(c, "SELECT COUNT(*) n FROM history")[0]["n"],
                "feedback": rows(c, "SELECT rating, COUNT(*) n FROM feedback GROUP BY rating")}


# ---- settings
def get_setting(key, default=""):
    with db() as c:
        r = c.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return r["value"] if r else default


def set_setting(key, value):
    with db() as c:
        c.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, str(value)))


# ---- profile and learner dashboard
def set_display_name(uid, name):
    with db() as c:
        c.execute("UPDATE users SET display_name=? WHERE id=?", (name, uid))


def set_password_hash(uid, pw_hash):
    with db() as c:
        c.execute("UPDATE users SET pw_hash=? WHERE id=?", (pw_hash, uid))


def my_stats(uid):
    """Numbers for the learner dashboard: totals, day streak, last 7 days, topics, recent questions."""
    with db() as c:
        t = rows(c, "SELECT COUNT(*) total, COALESCE(SUM(grounded),0) answered FROM history WHERE user_id=?", (uid,))[0]
        helpful = rows(c, "SELECT COUNT(*) n FROM feedback WHERE user_id=? AND rating='helpful'", (uid,))[0]["n"]
        days = {r["d"]: r["n"] for r in rows(c, "SELECT substr(created_at,1,10) d, COUNT(*) n FROM history WHERE user_id=? GROUP BY d", (uid,))}
        topics = rows(c, "SELECT topic, COUNT(*) n FROM history WHERE user_id=? AND grounded=1 AND topic IS NOT NULL GROUP BY topic ORDER BY n DESC LIMIT 6", (uid,))
        recent = rows(c, "SELECT id, question, grounded, topic, created_at FROM history WHERE user_id=? ORDER BY id DESC LIMIT 5", (uid,))
    today = datetime.datetime.now(datetime.timezone.utc).date()
    week = [{"day": (today - datetime.timedelta(days=i)).isoformat(), "n": days.get((today - datetime.timedelta(days=i)).isoformat(), 0)} for i in range(6, -1, -1)]
    streak, d = 0, today
    if days.get(d.isoformat(), 0) == 0:
        d -= datetime.timedelta(days=1)          # a streak is not lost until a whole day is missed
    while days.get(d.isoformat(), 0) > 0:
        streak += 1
        d -= datetime.timedelta(days=1)
    return {"total": t["total"], "answered": t["answered"], "helpful": helpful, "streak": streak,
            "topics_count": len(topics), "topics": topics, "week": week, "recent": recent}
