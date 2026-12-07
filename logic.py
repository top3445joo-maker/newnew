import random
from fractions import Fraction

TASKS_PER_DAY = 5
POINTS_PER_TASK = 10
HINTS_PER_WEEK = 3
PREMIUM_HINTS_PER_WEEK = 5
CARD_CHANCE = 0.2
DUEL_WIN = 3
DUEL_PRIZE = 30


def same_answer(given, right):
    try:
        return Fraction(given.replace(",", ".").replace(" ", "")) == Fraction(right.replace(",", "."))
    except (ValueError, ZeroDivisionError):
        return given.strip().lower() == right.strip().lower()


def points_for(ok, premium):
    if not ok:
        return 0
    return POINTS_PER_TASK * 2 if premium else POINTS_PER_TASK


def hints_limit(premium):
    return PREMIUM_HINTS_PER_WEEK if premium else HINTS_PER_WEEK


def grade(right):
    return max(1, right)


def level_from_test(results):
    right = {1: 0, 2: 0, 3: 0}
    for level, topic, ok in results:
        right[level] += ok
    if right[3] >= 2 and right[2] >= 2:
        return 3
    if right[2] >= 2 or right[1] >= 4:
        return 2
    return 1


def weak_topics(results):
    total, right = {}, {}
    for level, topic, ok in results:
        total[topic] = total.get(topic, 0) + 1
        right[topic] = right.get(topic, 0) + ok
    return [t for t in total if right[t] / total[t] < 0.5]


def check_answers(sent, tasks, premium=False):
    checked = []
    seen = set()
    for a in sent:
        task = tasks.get(a["id"])
        if task and task["id"] not in seen and not task["is_card"]:
            seen.add(task["id"])
            checked.append((task["id"], a["answer"], same_answer(a["answer"], task["answer"])))
    points = sum(points_for(ok, premium) for _, _, ok in checked)
    return checked, points


def caught_card(right_count):
    return any(random.random() < CARD_CHANCE for _ in range(right_count))
