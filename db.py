"""SQLite: who tracks which movie at which cinema, and which alerts were already sent."""
import os
import sqlite3
from contextlib import closing

# On Render, point DB_PATH at the persistent disk (e.g. /data/alerts.db) so subscriptions survive restarts
DB_PATH = os.getenv("DB_PATH", "alerts.db")


def _conn():
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    return c


def init_db():
    os.makedirs(os.path.dirname(os.path.abspath(DB_PATH)), exist_ok=True)
    with closing(_conn()) as c, c:
        c.executescript(
            """
            CREATE TABLE IF NOT EXISTS subscriptions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                movie_id TEXT NOT NULL,
                movie_title TEXT NOT NULL,
                cinema_id TEXT NOT NULL,
                cinema_name TEXT NOT NULL,
                UNIQUE (user_id, movie_id, cinema_id)
            );
            -- one row per (user, movie, cinema, date, source) we've alerted about,
            -- so a show appearing later on a *new* source triggers a fresh alert
            CREATE TABLE IF NOT EXISTS notified (
                user_id INTEGER NOT NULL,
                movie_id TEXT NOT NULL,
                cinema_id TEXT NOT NULL,
                show_date TEXT NOT NULL,
                source TEXT NOT NULL,
                PRIMARY KEY (user_id, movie_id, cinema_id, show_date, source)
            );
            """
        )


def add_subscriptions(user_id, rows):
    """rows: iterable of (movie_id, movie_title, cinema_id, cinema_name). Returns count newly added."""
    added = 0
    with closing(_conn()) as c, c:
        for movie_id, movie_title, cinema_id, cinema_name in rows:
            cur = c.execute(
                "INSERT OR IGNORE INTO subscriptions "
                "(user_id, movie_id, movie_title, cinema_id, cinema_name) VALUES (?,?,?,?,?)",
                (user_id, movie_id, movie_title, cinema_id, cinema_name),
            )
            added += cur.rowcount
    return added


def count_subscriptions(user_id):
    with closing(_conn()) as c:
        return c.execute("SELECT COUNT(*) FROM subscriptions WHERE user_id=?", (user_id,)).fetchone()[0]


def user_subscriptions(user_id):
    with closing(_conn()) as c:
        return c.execute(
            "SELECT * FROM subscriptions WHERE user_id=? ORDER BY movie_title, cinema_name",
            (user_id,),
        ).fetchall()


def user_cinema_ids(user_id):
    with closing(_conn()) as c:
        rows = c.execute(
            "SELECT DISTINCT cinema_id FROM subscriptions WHERE user_id=?", (user_id,)
        ).fetchall()
        return {r["cinema_id"] for r in rows}


def remove_subscription(sub_id, user_id):
    with closing(_conn()) as c, c:
        c.execute("DELETE FROM subscriptions WHERE id=? AND user_id=?", (sub_id, user_id))


def remove_movie(user_id, movie_id):
    with closing(_conn()) as c, c:
        c.execute("DELETE FROM subscriptions WHERE user_id=? AND movie_id=?", (user_id, movie_id))


def remove_user(user_id):
    """Called when a user blocks the bot."""
    with closing(_conn()) as c, c:
        c.execute("DELETE FROM subscriptions WHERE user_id=?", (user_id,))
        c.execute("DELETE FROM notified WHERE user_id=?", (user_id,))


def all_subscriptions():
    with closing(_conn()) as c:
        return c.execute("SELECT * FROM subscriptions").fetchall()


def was_notified(user_id, movie_id, cinema_id, show_date, source):
    with closing(_conn()) as c:
        return (
            c.execute(
                "SELECT 1 FROM notified WHERE user_id=? AND movie_id=? AND cinema_id=? "
                "AND show_date=? AND source=?",
                (user_id, movie_id, cinema_id, show_date, source),
            ).fetchone()
            is not None
        )


def mark_notified(user_id, movie_id, cinema_id, show_date, source):
    with closing(_conn()) as c, c:
        c.execute(
            "INSERT OR IGNORE INTO notified VALUES (?,?,?,?,?)",
            (user_id, movie_id, cinema_id, show_date, source),
        )
