import asyncio
import json
from datetime import date
from urllib.parse import quote

import aiohttp
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (BotCommand, CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, Message,
                           ReplyKeyboardMarkup, WebAppInfo)

import database
import logic
import payments
from config import ADMIN_ID, BOT_TOKEN, WEBAPP_URL

bot = Bot(BOT_TOKEN)
dp = Dispatcher()

HELP = """Задачи дня (5 в день): кнопка «Играть» внизу или /task в чате
/hint — подсказка к задаче в чате
/stats — статистика, /top — рейтинг, /cards — карточки
/test — мини-тест на уровень, /level 1-3 — сменить уровень

/shop — магазин, /buy номер — купить, /my — мои вещи
/code — мой код, /friend КОД — добавить друга, /friends — друзья
/room — мини-олимпиада с другом, /join КОД — войти
/olymp — олимпиады, /note 2026-12-20 текст — напоминание, /notes — заметки

Составитель: /add, /olymp название; дата
Администратор: /role"""


class Test(StatesGroup):
    answering = State()


class Day(StatesGroup):
    answering = State()


def task_text(task):
    text = f"{task['topic']}\n\n{task['text']}"
    if task["options"]:
        text += "\n\nВарианты: " + ", ".join(task["options"].split(";"))
    return text


def tasks_left(user):
    return max(0, logic.TASKS_PER_DAY - len(database.today_answers(user)))


def play_keyboard(user):
    tasks = [{"id": t["id"], "text": t["text"], "answer": t["answer"], "options": t["options"]}
             for t in database.tasks_for_day(user, tasks_left(user))]
    data = {"name": user["name"], "points": user["points"], "tasks": tasks}
    url = WEBAPP_URL + "?d=" + quote(json.dumps(data, ensure_ascii=False))
    return ReplyKeyboardMarkup(resize_keyboard=True, keyboard=[[KeyboardButton(text="Играть", web_app=WebAppInfo(url=url))]])


def day_done_text(user):
    done = database.today_answers(user)
    right = sum(a["is_correct"] for a in done)
    return f"Задачи на сегодня решены: верно {right} из {len(done)}. Оценка за день: {logic.grade(right)}."


async def need_user(message):
    user = database.get_user(message.from_user.id)
    if not user:
        await message.answer("Сначала нажми /start")
    return user


# ---------- регистрация и уровень ----------

@dp.message(Command("start"))
async def start(message: Message, state: FSMContext):
    await state.clear()
    role = "admin" if message.from_user.id == ADMIN_ID else "student"
    user = database.get_user(message.from_user.id) or database.create_user(message.from_user.id, message.from_user.first_name, role)
    if user["level"]:
        return await message.answer(f"С возвращением, {user['name']}! Уровень {user['level']}, очков {user['points']}.\n\n{HELP}",
                                    reply_markup=play_keyboard(user))
    buttons = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"Уровень {n}", callback_data=f"level:{n}") for n in (1, 2, 3)],
        [InlineKeyboardButton(text="Пройти мини-тест из 10 задач", callback_data="test")],
    ])
    await message.answer(f"Привет, {user['name']}! Выбери уровень сам или пройди мини-тест, и я определю его.", reply_markup=buttons)


@dp.message(Command("help"))
async def help_(message: Message):
    await message.answer(HELP)


@dp.message(Command("myid"))
async def myid(message: Message):
    await message.answer(f"Твой Telegram id: {message.from_user.id}")


@dp.callback_query(F.data.startswith("level:"))
async def choose_level(call: CallbackQuery):
    level = int(call.data.split(":")[1])
    database.set_level(call.from_user.id, level)
    await call.message.edit_text(f"Уровень {level}.")
    await call.message.answer(HELP, reply_markup=play_keyboard(database.get_user(call.from_user.id)))
    await call.answer()


@dp.message(Command("level"))
async def level(message: Message, command: CommandObject):
    user = await need_user(message)
    if not user:
        return
    if command.args not in ("1", "2", "3"):
        return await message.answer("Напиши уровень: /level 1, /level 2 или /level 3")
    database.set_level(message.from_user.id, int(command.args))
    await message.answer(f"Уровень {command.args}. Новые задачи уже в кнопке «Играть»",
                         reply_markup=play_keyboard(database.get_user(message.from_user.id)))


@dp.callback_query(F.data == "test")
async def test_button(call: CallbackQuery, state: FSMContext):
    await call.message.edit_reply_markup()
    await call.answer()
    await start_test(call.message, state)


@dp.message(Command("test"))
async def test_command(message: Message, state: FSMContext):
    if await need_user(message):
        await start_test(message, state)


async def start_test(message, state):
    tasks = database.test_tasks()
    await state.set_state(Test.answering)
    await state.update_data(ids=[t["id"] for t in tasks], index=0, results=[])
    await message.answer(f"Мини-тест: {len(tasks)} задач, ответ пиши сообщением. Выйти: /cancel\n\nЗадача 1 из {len(tasks)}. {task_text(tasks[0])}")


@dp.message(Command("cancel"))
async def cancel(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Остановлено. Задача дня: /task")


# ---------- задачи дня в чате ----------

@dp.message(Command("task"))
async def task(message: Message, state: FSMContext):
    user = await need_user(message)
    if not user:
        return
    if not user["level"]:
        return await message.answer("Сначала выбери уровень: /start")
    data = await state.get_data()
    if await state.get_state() == Day.answering.state:
        return await message.answer(task_text(database.get_task(data["task_id"])) + "\n\nПодсказка: /hint")
    done = database.today_answers(user)
    if len(done) >= logic.TASKS_PER_DAY:
        return await message.answer(day_done_text(user) + " Приходи завтра!")
    t, repeat = database.next_day_task(user)
    if not t:
        return await message.answer("Задачи твоего уровня закончились, скоро добавим новые")
    await state.set_state(Day.answering)
    await state.update_data(task_id=t["id"], hint=False)
    head = f"Задача {len(done) + 1} из {logic.TASKS_PER_DAY}" + (" (повтор ошибки)" if repeat else "")
    await message.answer(f"{head}. {task_text(t)}\n\nНапиши ответ. Подсказка: /hint")


@dp.message(Command("hint"))
async def hint(message: Message, state: FSMContext):
    user = await need_user(message)
    if not user:
        return
    if await state.get_state() != Day.answering.state:
        return await message.answer("Подсказки есть к задачам дня в чате: /task")
    data = await state.get_data()
    t = database.get_task(data["task_id"])
    if data["hint"]:
        return await message.answer(f"Подсказка: {t['hint'] or 'к этой задаче подсказки нет'}")
    if not t["hint"]:
        return await message.answer("К этой задаче подсказки нет")
    limit = logic.hints_limit(database.is_premium(user))
    used = database.hints_used_week(user)
    if used >= limit:
        if user["hints_extra"] <= 0:
            return await message.answer(f"Подсказки на неделю закончились ({limit} из {limit}). Купить ещё: /shop")
        database.use_extra_hint(user)
        left = f"Осталось купленных: {user['hints_extra'] - 1}"
    else:
        left = f"Осталось на неделю: {limit - used - 1}"
    await state.update_data(hint=True)
    await message.answer(f"Подсказка: {t['hint']}\n{left}")


# ---------- ответы из веб-приложения ----------

@dp.message(F.web_app_data)
async def game_result(message: Message):
    user = await need_user(message)
    if not user:
        return
    sent = json.loads(message.web_app_data.data)["answers"]
    done_today = {a["task_id"] for a in database.today_answers(user)}
    # задачи, решённые сегодня в чате, второй раз не засчитываем; всего не больше 5 в день
    sent = [a for a in sent if a["id"] not in done_today][:tasks_left(user)]
    tasks = database.get_tasks([a["id"] for a in sent]) if sent else {}
    checked, points = logic.check_answers(sent, tasks, database.is_premium(user))
    if not checked:
        return await message.answer("Новых ответов нет", reply_markup=play_keyboard(user))
    streak = database.save_answers(user, checked, points)
    right = sum(ok for _, _, ok in checked)
    text = f"Верно {right} из {len(checked)}, +{points} очков. Серия: {streak} дн."
    if logic.caught_card(right):
        card = database.give_random_card(user)
        if card:
            text += f"\nТы поймал карточку «{card['text'].removeprefix('Карточка: ')}»! /cards"
    user = database.get_user(message.from_user.id)
    if tasks_left(user) == 0:
        text += "\n" + day_done_text(user)
    await message.answer(text + f"\nВсего очков: {user['points']}", reply_markup=play_keyboard(user))


# ---------- статистика ----------

@dp.message(Command("stats"))
async def stats(message: Message):
    user = await need_user(message)
    if not user:
        return
    total, right, cards = database.stats(user)
    percent = round(100 * right / total) if total else 0
    premium = database.is_premium(user)
    hints_left = max(0, logic.hints_limit(premium) - database.hints_used_week(user)) + user["hints_extra"]
    await message.answer(f"Уровень: {user['level'] or 'не выбран'}\nОчки: {user['points']}\nСерия: {user['streak']} дн.\n"
                         f"Сегодня решено: {logic.TASKS_PER_DAY - tasks_left(user)} из {logic.TASKS_PER_DAY}\n"
                         f"Верно всего: {right} из {total} ({percent}%)\nКарточек: {cards}\nПодсказок осталось: {hints_left}"
                         + ("\nПремиум до " + user["premium_until"] if premium else ""))


@dp.message(Command("top"))
async def top(message: Message):
    rows = database.top_users()
    text = "\n".join(f"{i}. {r['name']} — {r['points']}" for i, r in enumerate(rows, 1))
    await message.answer("Рейтинг:\n" + (text or "пока пусто"))


@dp.message(Command("cards"))
async def cards(message: Message):
    user = await need_user(message)
    if not user:
        return
    rows = database.my_cards(user)
    text = "\n".join(f"• {c['text'].removeprefix('Карточка: ')} ({c['topic']})" for c in rows)
    await message.answer("Твои карточки:\n" + text if rows else "Карточек пока нет. Они иногда выпадают за верные ответы в «Играть»")


# ---------- магазин и оплата ----------

@dp.message(Command("shop"))
async def shop(message: Message):
    lines = []
    for item in database.shop():
        price = f"{item['price_points']} очков" if item["price_points"] else f"{item['price_money']} тг"
        lines.append(f"{item['id']}. {item['name']} — {price}")
    await message.answer("Магазин:\n" + "\n".join(lines) + "\n\nКупить: /buy номер")


@dp.message(Command("buy"))
async def buy(message: Message, command: CommandObject):
    user = await need_user(message)
    if not user:
        return
    item = database.shop_item(int(command.args)) if command.args and command.args.isdigit() else None
    if not item:
        return await message.answer("Напиши номер товара из /shop, например /buy 1")
    if item["price_points"]:
        if database.buy_for_points(user, item):
            return await message.answer(f"Куплено: {item['name']}. Твои вещи: /my")
        return await message.answer(f"Не хватает очков: нужно {item['price_points']}, у тебя {user['points']}")
    if not payments.enabled():
        return await message.answer("Оплата не подключена: впишите ключи Freedom Pay в config.py")
    order_id = database.create_order(user, item)
    try:
        payment_id, link = await payments.create_payment(order_id, item["price_money"], item["name"])
    except aiohttp.ClientError:
        return await message.answer("Сервис оплаты не ответил, попробуй позже")
    if not link:
        return await message.answer("Freedom Pay отказал в платеже, проверьте ключи в config.py")
    database.save_payment(order_id, payment_id)
    await message.answer(f"Заказ №{order_id}: {item['name']}, {item['price_money']} тг\nОплатить: {link}\n"
                         f"После оплаты напиши /paid {order_id}")


@dp.message(Command("paid"))
async def paid(message: Message, command: CommandObject):
    user = await need_user(message)
    if not user:
        return
    payment = database.payment_of(int(command.args), user) if command.args and command.args.isdigit() else None
    if not payment:
        return await message.answer("Такого заказа нет. Напиши /paid номер заказа")
    if payment["order_status"] == "paid":
        return await message.answer("Этот заказ уже оплачен и выдан")
    try:
        ok = await payments.is_paid(payment["provider_id"])
    except aiohttp.ClientError:
        return await message.answer("Сервис оплаты не ответил, попробуй позже")
    if ok and database.mark_paid(payment["order_id"]):
        return await message.answer("Оплата прошла, покупка выдана. /stats")
    await message.answer("Оплата пока не прошла")


@dp.message(Command("my"))
async def my(message: Message):
    user = await need_user(message)
    if not user:
        return
    items = database.my_items(user)
    await message.answer("Твои вещи:\n" + "\n".join(f"• {i['name']}" for i in items) if items else "Вещей пока нет: /shop")


# ---------- друзья ----------

@dp.message(Command("code"))
async def code(message: Message):
    user = await need_user(message)
    if user:
        await message.answer(f"Твой код дружбы: {user['friend_code']}\nДруг пишет: /friend {user['friend_code']}")


@dp.message(Command("friend"))
async def friend(message: Message, command: CommandObject):
    user = await need_user(message)
    if not user:
        return
    other = database.add_friend(user, (command.args or "").strip().upper())
    if not other:
        return await message.answer("Код не найден. Попроси друга прислать /code")
    await message.answer(f"Заявка для {other['name']} отправлена. Если он добавит тебя в ответ, вы станете друзьями")
    await bot.send_message(other["tg_id"], f"{user['name']} хочет дружить. Добавь в ответ: /friend {user['friend_code']}")


@dp.message(Command("friends"))
async def friends(message: Message):
    user = await need_user(message)
    if not user:
        return
    lines = []
    for f in database.friends(user):
        if f["status"] == "accepted":
            lines.append(f"• {f['name']} — {f['points']} очков")
        elif f["mine"]:
            lines.append(f"• {f['name']} — ждём ответа")
        else:
            lines.append(f"• {f['name']} — хочет дружить")
    await message.answer("Друзья:\n" + "\n".join(lines) if lines else "Друзей пока нет. Твой код: /code")


# ---------- мини-олимпиада с другом ----------

@dp.message(Command("room"))
async def room(message: Message):
    user = await need_user(message)
    if not user:
        return
    if database.active_room(user):
        return await message.answer("Ты уже играешь. Отвечай на задачу")
    code = database.create_room(user)
    await message.answer(f"Комната {code}. Друг пишет /join {code}, и игра начнётся. До {logic.DUEL_WIN} очков")


@dp.message(Command("join"))
async def join(message: Message, command: CommandObject):
    user = await need_user(message)
    if not user:
        return
    room = database.join_room(user, (command.args or "").strip())
    if not room:
        return await message.answer("Комнаты с таким кодом нет или игра уже идёт")
    for p in database.room_players(room):
        await bot.send_message(p["tg_id"], f"Мини-олимпиада началась! Кто первым ответит верно, тот получает очко. До {logic.DUEL_WIN}")
    await send_room_task(room)


async def send_room_task(room):
    players = database.room_players(room)
    task = database.random_task(min(p["level"] or 1 for p in players))
    database.set_room_task(room, task)
    for p in players:
        await bot.send_message(p["tg_id"], task_text(task))


# ---------- календарь ----------

@dp.message(Command("olymp"))
async def olymp(message: Message, command: CommandObject):
    user = await need_user(message)
    if not user:
        return
    if not command.args:
        lines = [f"• {o['title']} — {o['starts_on'] or 'дата уточняется'}" for o in database.olympiads()]
        return await message.answer("Олимпиады:\n" + "\n".join(lines) + "\n\nНапоминание себе: /note 2026-12-20 текст")
    if user["role"] not in ("manager", "admin"):
        return await message.answer("Нет прав: добавлять олимпиады может только составитель")
    parts = [p.strip() for p in command.args.split(";")]
    try:
        day = date.fromisoformat(parts[1]).isoformat() if len(parts) > 1 else None
    except ValueError:
        return await message.answer("Формат: /olymp название; 2027-01-15")
    database.add_olympiad(parts[0], day)
    await message.answer("Олимпиада добавлена")


@dp.message(Command("note"))
async def note(message: Message, command: CommandObject):
    user = await need_user(message)
    if not user:
        return
    parts = (command.args or "").split(maxsplit=1)
    try:
        day = date.fromisoformat(parts[0])
    except (IndexError, ValueError):
        return await message.answer("Формат: /note 2026-12-20 Областная олимпиада")
    if day <= date.today() or len(parts) < 2:
        return await message.answer("Нужна будущая дата и текст: /note 2026-12-20 Областная олимпиада")
    remind = database.add_note(user, parts[1], day.isoformat())
    await message.answer(f"Записал. Напомню {remind}")


@dp.message(Command("notes"))
async def notes(message: Message):
    user = await need_user(message)
    if not user:
        return
    rows = database.my_notes(user)
    await message.answer("Заметки:\n" + "\n".join(f"• {n['starts_on']} — {n['title']}" for n in rows) if rows else "Заметок нет")


# ---------- роли ----------

@dp.message(Command("add"))
async def add(message: Message):
    user = await need_user(message)
    if not user:
        return
    if user["role"] not in ("manager", "admin"):
        return await message.answer("Нет прав: добавлять задачи может только составитель")
    parts = [p.strip() for p in message.text.removeprefix("/add").split(";")]
    if len(parts) < 4 or parts[1] not in ("1", "2", "3"):
        return await message.answer("Формат: /add тема; уровень 1-3; текст; ответ; подсказка; вар1|вар2|вар3")
    hint_text = parts[4] if len(parts) > 4 and parts[4] else None
    options = parts[5].replace("|", ";") if len(parts) > 5 and parts[5] else None
    database.add_task(parts[0], int(parts[1]), parts[2], parts[3], hint_text, options)
    await message.answer("Задача добавлена")


@dp.message(Command("role"))
async def role(message: Message, command: CommandObject):
    user = await need_user(message)
    if not user:
        return
    if user["role"] != "admin":
        return await message.answer("Нет прав: назначать роли может только администратор")
    args = (command.args or "").split()
    if len(args) != 2 or not args[0].isdigit() or args[1] not in ("manager", "student"):
        return await message.answer("Формат: /role telegram_id manager или student")
    if database.set_role(int(args[0]), args[1]):
        return await message.answer("Готово")
    await message.answer("Такого пользователя нет, пусть сначала нажмёт /start")


# ---------- ответы текстом: мини-тест, задача дня, мини-олимпиада ----------

@dp.message(Test.answering, F.text)
async def test_answer(message: Message, state: FSMContext):
    data = await state.get_data()
    t = database.get_task(data["ids"][data["index"]])
    ok = logic.same_answer(message.text, t["answer"])
    results = data["results"] + [(t["level"], t["topic"], ok)]
    index = data["index"] + 1
    reply = "Верно!" if ok else f"Неверно, ответ {t['answer']}"
    if index < len(data["ids"]):
        await state.update_data(index=index, results=results)
        nxt = database.get_task(data["ids"][index])
        return await message.answer(f"{reply}\n\nЗадача {index + 1} из {len(data['ids'])}. {task_text(nxt)}")
    await state.clear()
    level = logic.level_from_test(results)
    database.set_level(message.from_user.id, level)
    weak = logic.weak_topics(results)
    right = sum(ok for _, _, ok in results)
    await message.answer(f"{reply}\n\nТест окончен: верно {right} из {len(results)}. Твой уровень: {level}.\n"
                         + (f"Стоит подтянуть: {', '.join(weak)}." if weak else "Слабых тем нет.")
                         + "\n\nЗадачи дня: кнопка «Играть» или /task",
                         reply_markup=play_keyboard(database.get_user(message.from_user.id)))


@dp.message(Day.answering, F.text)
async def day_answer(message: Message, state: FSMContext):
    user = database.get_user(message.from_user.id)
    data = await state.get_data()
    t = database.get_task(data["task_id"])
    await state.clear()
    if t["id"] in {a["task_id"] for a in database.today_answers(user)} or tasks_left(user) == 0:
        return await message.answer("Эту задачу ты уже решил в «Играть». Следующая: /task")
    ok = logic.same_answer(message.text, t["answer"])
    points = logic.points_for(ok, database.is_premium(user))
    streak = database.save_answer(user, t, message.text, ok, data["hint"], points)
    reply = f"Верно! +{points} очков. Серия: {streak} дн." if ok else f"Неверно, ответ {t['answer']}. Задача вернётся в повторе."
    user = database.get_user(message.from_user.id)
    if tasks_left(user) == 0:
        return await message.answer(f"{reply}\n\n{day_done_text(user)}", reply_markup=play_keyboard(user))
    await message.answer(f"{reply}\nСледующая: /task", reply_markup=play_keyboard(user))


@dp.message(F.text)
async def text(message: Message):
    user = database.get_user(message.from_user.id)
    room = database.active_room(user) if user else None
    if not room:
        return await message.answer("Задачи дня: кнопка «Играть» или /task. Все команды: /help")
    if not room["task_id"]:
        return await message.answer("Задачу уже решили, жди следующую")
    task = database.get_task(room["task_id"])
    ok = logic.same_answer(message.text, task["answer"])
    database.room_answer(room, user, task, ok)
    if not ok:
        return await message.answer("Неверно, пробуй ещё")
    players = database.room_players(room)
    score = ", ".join(f"{p['name']} {p['score']}" for p in players)
    winner = next((p for p in players if p["score"] >= logic.DUEL_WIN), None)
    for p in players:
        await bot.send_message(p["tg_id"], f"Очко у {user['name']}! Ответ {task['answer']}. Счёт: {score}")
    if winner:
        database.finish_room(room, winner, logic.DUEL_PRIZE)
        for p in players:
            await bot.send_message(p["tg_id"], f"Победил {winner['name']}! +{logic.DUEL_PRIZE} очков победителю")
        return
    await asyncio.sleep(1.5)
    await send_room_task(room)


async def reminders():
    while True:
        for r in database.due_reminders():
            await bot.send_message(r["tg_id"], f"Напоминание: завтра, {r['starts_on']}, {r['title']}")
        await asyncio.sleep(60)


async def main():
    await bot.set_my_commands([BotCommand(command=c, description=d) for c, d in [
        ("task", "задача дня"), ("hint", "подсказка"), ("stats", "статистика"), ("top", "рейтинг"), ("shop", "магазин"),
        ("friends", "друзья"), ("room", "мини-олимпиада"), ("olymp", "олимпиады"), ("help", "все команды")]])
    asyncio.create_task(reminders())
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
