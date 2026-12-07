import os
import random
import sqlite3
import string
from datetime import date, datetime, timedelta

from config import DB_PATH

db = sqlite3.connect(DB_PATH)
db.row_factory = sqlite3.Row
db.execute("PRAGMA foreign_keys = ON")

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "schema.sql"), encoding="utf-8") as f:
    db.executescript(f.read())


def get_user(tg_id):
    return db.execute("SELECT * FROM users WHERE tg_id = ?", (tg_id,)).fetchone()


def create_user(tg_id, name, role="student"):
    code = "".join(random.choices(string.ascii_uppercase + string.digits, k=6))
    db.execute("INSERT OR IGNORE INTO users (tg_id, name, role, friend_code) VALUES (?, ?, ?, ?)", (tg_id, name, role, code))
    db.commit()
    return get_user(tg_id)


def set_level(tg_id, level):
    db.execute("UPDATE users SET level = ? WHERE tg_id = ?", (level, tg_id))
    db.commit()


def set_role(tg_id, role):
    changed = db.execute("UPDATE users SET role = ? WHERE tg_id = ? AND role != 'admin'", (role, tg_id)).rowcount
    db.commit()
    return changed > 0


def is_premium(user):
    return bool(user["premium_until"]) and user["premium_until"] >= date.today().isoformat()


def get_task(task_id):
    return db.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()


def test_tasks():
    tasks = []
    for level, count in ((1, 4), (2, 3), (3, 3)):
        tasks += db.execute("SELECT * FROM tasks WHERE level = ? AND is_card = 0 ORDER BY RANDOM() LIMIT ?",
                            (level, count)).fetchall()
    return tasks


def today_answers(user):
    return db.execute("SELECT * FROM answers WHERE user_id = ? AND day = ?", (user["id"], date.today().isoformat())).fetchall()


def next_day_task(user, skip=()):
    skip = list(skip) or [0]
    marks = ",".join("?" * len(skip))
    today = date.today().isoformat()
    repeats_today = db.execute("""
        SELECT COUNT(*) FROM answers a WHERE a.user_id = ? AND a.day = ?
        AND EXISTS (SELECT 1 FROM answers b WHERE b.user_id = a.user_id AND b.task_id = a.task_id AND b.day < a.day)""",
                               (user["id"], today)).fetchone()[0]
    planned_repeats = db.execute(f"""
        SELECT COUNT(DISTINCT task_id) FROM answers WHERE user_id = ? AND task_id IN ({marks})""", (user["id"], *skip)).fetchone()[0]
    if repeats_today + planned_repeats < 2:
        repeat = db.execute(f"""
            SELECT t.* FROM tasks t JOIN answers a ON a.task_id = t.id
            WHERE a.user_id = ? AND t.id NOT IN ({marks}) GROUP BY t.id
            HAVING MAX(a.is_correct) = 0 AND MAX(a.day) < ? LIMIT 1""", (user["id"], *skip, today)).fetchone()
        if repeat:
            return repeat, True
    new = db.execute(f"""
        SELECT * FROM tasks WHERE level = ? AND is_card = 0
        AND id NOT IN (SELECT task_id FROM answers WHERE user_id = ?) AND id NOT IN ({marks}) ORDER BY RANDOM() LIMIT 1""",
                     (user["level"], user["id"], *skip)).fetchone()
    if new:
        return new, False
    old = db.execute(f"""
        SELECT * FROM tasks WHERE level = ? AND is_card = 0
        AND id NOT IN (SELECT task_id FROM answers WHERE user_id = ? AND day = ?) AND id NOT IN ({marks}) ORDER BY RANDOM() LIMIT 1""",
                     (user["level"], user["id"], today, *skip)).fetchone()
    return old, False


def save_answer(user, task, answer, ok, hint_used, points):
    streak = next_streak(user)
    today = date.today().isoformat()
    with db:
        db.execute("INSERT INTO answers (user_id, task_id, answer, is_correct, hint_used, day) VALUES (?, ?, ?, ?, ?, ?)",
                   (user["id"], task["id"], answer, ok, hint_used, today))
        db.execute("UPDATE users SET points = points + ?, streak = ?, last_day = ? WHERE id = ?",
                   (points, streak, today, user["id"]))
    return streak


def hints_used_week(user):
    week_ago = (date.today() - timedelta(days=7)).isoformat()
    return db.execute("SELECT COUNT(*) FROM answers WHERE user_id = ? AND hint_used = 1 AND day > ?",
                      (user["id"], week_ago)).fetchone()[0]


def use_extra_hint(user):
    db.execute("UPDATE users SET hints_extra = hints_extra - 1 WHERE id = ? AND hints_extra > 0", (user["id"],))
    db.commit()


def stats(user):
    total, right = db.execute("SELECT COUNT(*), COALESCE(SUM(is_correct), 0) FROM answers WHERE user_id = ?",
                              (user["id"],)).fetchone()
    cards = db.execute("SELECT COUNT(*) FROM user_cards WHERE user_id = ?", (user["id"],)).fetchone()[0]
    return total, right, cards


def add_task(topic, level, text, answer, hint=None, options=None):
    db.execute("INSERT INTO tasks (topic, level, text, answer, hint, options) VALUES (?, ?, ?, ?, ?, ?)",
               (topic, level, text, answer, hint, options))
    db.commit()


def olympiads():
    return db.execute("SELECT * FROM calendar_events WHERE user_id IS NULL ORDER BY starts_on IS NULL, starts_on").fetchall()


def add_olympiad(title, starts_on):
    db.execute("INSERT INTO calendar_events (title, starts_on) VALUES (?, ?)", (title, starts_on))
    db.commit()


def next_streak(user):
    today = date.today()
    last = date.fromisoformat(user["last_day"]) if user["last_day"] else None
    if last == today:
        return user["streak"]
    if last == today - timedelta(days=1):
        return user["streak"] + 1
    return 1


def save_answers(user, checked, points):
    streak = next_streak(user)
    today = date.today().isoformat()
    with db:
        db.executemany("INSERT INTO answers (user_id, task_id, answer, is_correct, day) VALUES (?, ?, ?, ?, ?)",
                       [(user["id"], task_id, answer, ok, today) for task_id, answer, ok in checked])
        db.execute("UPDATE users SET points = points + ?, streak = ?, last_day = ? WHERE id = ?",
                   (points, streak, today, user["id"]))
    return streak


def tasks_for_day(user, left):
    tasks = []
    for _ in range(left):
        t, repeat = next_day_task(user, [x["id"] for x in tasks])
        if not t:
            break
        tasks.append(t)
    return tasks


def user_by_id(user_id):
    return db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()


def top_users(limit=5):
    return db.execute("SELECT name, points FROM users ORDER BY points DESC LIMIT ?", (limit,)).fetchall()


def get_tasks(ids):
    marks = ",".join("?" * len(ids))
    return {t["id"]: t for t in db.execute(f"SELECT * FROM tasks WHERE id IN ({marks})", ids)}


def random_task(level):
    return db.execute("SELECT * FROM tasks WHERE level = ? AND is_card = 0 ORDER BY RANDOM() LIMIT 1", (level,)).fetchone()


def give_random_card(user):
    card = db.execute("""
        SELECT * FROM tasks WHERE is_card = 1
        AND id NOT IN (SELECT task_id FROM user_cards WHERE user_id = ?) ORDER BY RANDOM() LIMIT 1""", (user["id"],)).fetchone()
    if card:
        db.execute("INSERT INTO user_cards (user_id, task_id) VALUES (?, ?)", (user["id"], card["id"]))
        db.commit()
    return card


def my_cards(user):
    return db.execute("SELECT t.* FROM tasks t JOIN user_cards c ON c.task_id = t.id WHERE c.user_id = ?", (user["id"],)).fetchall()


def shop():
    return db.execute("SELECT * FROM shop_items ORDER BY id").fetchall()


def shop_item(item_id):
    return db.execute("SELECT * FROM shop_items WHERE id = ?", (item_id,)).fetchone()


def my_items(user):
    return db.execute("SELECT s.* FROM shop_items s JOIN user_items u ON u.item_id = s.id WHERE u.user_id = ?", (user["id"],)).fetchall()


def give_item(user_id, item):
    if item["kind"] == "premium":
        start = max(date.today().isoformat(), user_by_id(user_id)["premium_until"] or "")
        until = (date.fromisoformat(start) + timedelta(days=30)).isoformat()
        db.execute("UPDATE users SET premium_until = ? WHERE id = ?", (until, user_id))
    elif item["kind"] == "hints":
        db.execute("UPDATE users SET hints_extra = hints_extra + 5 WHERE id = ?", (user_id,))
    else:
        db.execute("INSERT INTO user_items (user_id, item_id) VALUES (?, ?)", (user_id, item["id"]))


def buy_for_points(user, item):
    with db:
        paid = db.execute("UPDATE users SET points = points - ? WHERE id = ? AND points >= ?",
                          (item["price_points"], user["id"], item["price_points"])).rowcount
        if paid:
            give_item(user["id"], item)
    return paid > 0


def create_order(user, item):
    cur = db.execute("INSERT INTO orders (user_id, item_id, amount) VALUES (?, ?, ?)", (user["id"], item["id"], item["price_money"]))
    db.commit()
    return cur.lastrowid


def save_payment(order_id, provider_id):
    db.execute("INSERT INTO payments (order_id, provider_id, status) VALUES (?, ?, 'new')", (order_id, provider_id))
    db.commit()


def payment_of(order_id, user):
    return db.execute("""
        SELECT p.*, o.status AS order_status, o.item_id FROM payments p JOIN orders o ON o.id = p.order_id
        WHERE o.id = ? AND o.user_id = ?""", (order_id, user["id"])).fetchone()


def mark_paid(order_id):
    with db:
        changed = db.execute("UPDATE orders SET status = 'paid' WHERE id = ? AND status = 'new'", (order_id,)).rowcount
        if not changed:
            return False
        db.execute("UPDATE payments SET status = 'success', paid_at = ? WHERE order_id = ?", (datetime.now().isoformat(" ", "seconds"), order_id))
        order = db.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        give_item(order["user_id"], shop_item(order["item_id"]))
    return True


def add_friend(user, code):
    friend = db.execute("SELECT * FROM users WHERE friend_code = ?", (code,)).fetchone()
    if not friend or friend["id"] == user["id"]:
        return None
    back = db.execute("SELECT 1 FROM friendships WHERE user_id = ? AND friend_id = ?", (friend["id"], user["id"])).fetchone()
    with db:
        db.execute("INSERT OR IGNORE INTO friendships (user_id, friend_id) VALUES (?, ?)", (user["id"], friend["id"]))
        if back:
            db.execute("UPDATE friendships SET status = 'accepted' WHERE user_id IN (?, ?) AND friend_id IN (?, ?)",
                       (user["id"], friend["id"], user["id"], friend["id"]))
    return friend


def friends(user):
    return db.execute("""
        SELECT u.name, u.points, f.status, f.user_id = ? AS mine FROM friendships f
        JOIN users u ON u.id = CASE WHEN f.user_id = ? THEN f.friend_id ELSE f.user_id END
        WHERE f.user_id = ? OR (f.friend_id = ? AND f.status = 'pending')""",
                      (user["id"], user["id"], user["id"], user["id"])).fetchall()


def create_room(user):
    code = "".join(random.choices(string.digits, k=4))
    cur = db.execute("INSERT INTO rooms (code, mode, owner_id) VALUES (?, 'duel', ?)", (code, user["id"]))
    db.execute("INSERT INTO room_players (room_id, user_id) VALUES (?, ?)", (cur.lastrowid, user["id"]))
    db.commit()
    return code


def join_room(user, code):
    room = db.execute("SELECT * FROM rooms WHERE code = ? AND status = 'waiting'", (code,)).fetchone()
    if not room or room["owner_id"] == user["id"]:
        return None
    db.execute("INSERT INTO room_players (room_id, user_id) VALUES (?, ?)", (room["id"], user["id"]))
    db.execute("UPDATE rooms SET status = 'playing' WHERE id = ?", (room["id"],))
    db.commit()
    return room


def active_room(user):
    return db.execute("""
        SELECT r.* FROM rooms r JOIN room_players p ON p.room_id = r.id
        WHERE p.user_id = ? AND r.status = 'playing'""", (user["id"],)).fetchone()


def room_players(room):
    return db.execute("""
        SELECT u.*, p.score FROM room_players p JOIN users u ON u.id = p.user_id WHERE p.room_id = ?""", (room["id"],)).fetchall()


def set_room_task(room, task):
    db.execute("UPDATE rooms SET task_id = ? WHERE id = ?", (task["id"], room["id"]))
    db.commit()


def room_answer(room, user, task, ok):
    with db:
        db.execute("INSERT INTO room_answers (room_id, user_id, task_id, is_correct) VALUES (?, ?, ?, ?)",
                   (room["id"], user["id"], task["id"], ok))
        if ok:
            db.execute("UPDATE room_players SET score = score + 1 WHERE room_id = ? AND user_id = ?", (room["id"], user["id"]))
            db.execute("UPDATE rooms SET task_id = NULL WHERE id = ?", (room["id"],))


def finish_room(room, winner, prize):
    with db:
        db.execute("UPDATE rooms SET status = 'finished', task_id = NULL WHERE id = ?", (room["id"],))
        db.execute("UPDATE room_players SET place = CASE WHEN user_id = ? THEN 1 ELSE 2 END WHERE room_id = ?", (winner["id"], room["id"]))
        db.execute("UPDATE users SET points = points + ? WHERE id = ?", (prize, winner["id"]))


def add_note(user, title, starts_on):
    remind = (date.fromisoformat(starts_on) - timedelta(days=1)).isoformat() + " 18:00"
    db.execute("INSERT INTO calendar_events (user_id, title, starts_on, remind_at) VALUES (?, ?, ?, ?)",
               (user["id"], title, starts_on, remind))
    db.commit()
    return remind


def my_notes(user):
    return db.execute("SELECT * FROM calendar_events WHERE user_id = ? ORDER BY starts_on", (user["id"],)).fetchall()


def due_reminders():
    now = datetime.now().isoformat(" ", "minutes")
    rows = db.execute("""
        SELECT c.id, c.title, c.starts_on, u.tg_id FROM calendar_events c JOIN users u ON u.id = c.user_id
        WHERE c.reminded = 0 AND c.remind_at <= ?""", (now,)).fetchall()
    db.executemany("UPDATE calendar_events SET reminded = 1 WHERE id = ?", [(r["id"],) for r in rows])
    db.commit()
    return rows
