PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    tg_id INTEGER UNIQUE NOT NULL,
    name TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'student' CHECK (role IN ('student', 'manager', 'admin')),
    level INTEGER CHECK (level IN (1, 2, 3)),
    points INTEGER NOT NULL DEFAULT 0,
    streak INTEGER NOT NULL DEFAULT 0,
    last_day TEXT,
    hints_extra INTEGER NOT NULL DEFAULT 0,
    premium_until TEXT,
    friend_code TEXT UNIQUE,
    email TEXT UNIQUE,
    password_hash TEXT
);

CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY,
    topic TEXT NOT NULL,
    level INTEGER NOT NULL,
    text TEXT NOT NULL,
    answer TEXT NOT NULL,
    options TEXT,
    hint TEXT,
    is_card INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS answers (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    task_id INTEGER NOT NULL REFERENCES tasks(id),
    answer TEXT NOT NULL,
    is_correct INTEGER NOT NULL,
    hint_used INTEGER NOT NULL DEFAULT 0,
    day TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS user_cards (
    user_id INTEGER NOT NULL REFERENCES users(id),
    task_id INTEGER NOT NULL REFERENCES tasks(id),
    PRIMARY KEY (user_id, task_id)
);

CREATE TABLE IF NOT EXISTS shop_items (
    id INTEGER PRIMARY KEY,
    kind TEXT NOT NULL CHECK (kind IN ('pet', 'pet_wear', 'profile_color', 'premium', 'hints')),
    name TEXT NOT NULL,
    price_points INTEGER,
    price_money INTEGER
);

CREATE TABLE IF NOT EXISTS user_items (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    item_id INTEGER NOT NULL REFERENCES shop_items(id),
    is_equipped INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS friendships (
    user_id INTEGER NOT NULL REFERENCES users(id),
    friend_id INTEGER NOT NULL REFERENCES users(id),
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'accepted')),
    PRIMARY KEY (user_id, friend_id)
);

CREATE TABLE IF NOT EXISTS rooms (
    id INTEGER PRIMARY KEY,
    code TEXT UNIQUE NOT NULL,
    mode TEXT NOT NULL CHECK (mode IN ('duel', 'team', 'race', 'host')),
    owner_id INTEGER NOT NULL REFERENCES users(id),
    status TEXT NOT NULL DEFAULT 'waiting' CHECK (status IN ('waiting', 'playing', 'finished')),
    task_id INTEGER REFERENCES tasks(id)
);

CREATE TABLE IF NOT EXISTS room_players (
    room_id INTEGER NOT NULL REFERENCES rooms(id),
    user_id INTEGER NOT NULL REFERENCES users(id),
    score INTEGER NOT NULL DEFAULT 0,
    place INTEGER,
    PRIMARY KEY (room_id, user_id)
);

CREATE TABLE IF NOT EXISTS room_answers (
    id INTEGER PRIMARY KEY,
    room_id INTEGER NOT NULL REFERENCES rooms(id),
    user_id INTEGER NOT NULL REFERENCES users(id),
    task_id INTEGER NOT NULL REFERENCES tasks(id),
    is_correct INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    item_id INTEGER NOT NULL REFERENCES shop_items(id),
    amount INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'new' CHECK (status IN ('new', 'paid', 'failed'))
);

CREATE TABLE IF NOT EXISTS payments (
    id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL REFERENCES orders(id),
    provider_id TEXT UNIQUE,
    status TEXT NOT NULL,
    paid_at TEXT
);

CREATE TABLE IF NOT EXISTS calendar_events (
    id INTEGER PRIMARY KEY,
    user_id INTEGER REFERENCES users(id),
    title TEXT NOT NULL,
    starts_on TEXT,
    remind_at TEXT,
    reminded INTEGER NOT NULL DEFAULT 0
);

INSERT OR IGNORE INTO tasks (id, topic, level, text, answer, options, hint, is_card) VALUES
    (1, 'Арифметика', 1, '7 × 8 = ?', '56', NULL, '7 × 8 = 7 × 4 × 2', 0),
    (2, 'Арифметика', 1, 'Сколько будет 15% от 200?', '30', NULL, '10% от 200 это 20', 0),
    (3, 'Геометрия', 1, 'Сумма углов треугольника в градусах?', '180', NULL, NULL, 0),
    (4, 'Комбинаторика', 1, 'Сколькими способами можно рассадить 3 человек на 3 стула?', '6', NULL, 'Первому 3 варианта, второму 2', 0),
    (5, 'Геометрия', 1, 'Сколько диагоналей у шестиугольника?', '9', NULL, 'Из каждой вершины 3 диагонали', 0),
    (6, 'Арифметика', 1, 'Какое число больше?', '0,5', '0,5;0,45;0,405;0,054', 'Допишите нули до одинаковой длины', 0),
    (7, 'Логика', 1, 'У Пети 3 сестры, у каждой сестры 1 брат. Сколько детей в семье?', '4', NULL, 'Брат у всех сестёр один и тот же', 0),
    (8, 'Арифметика', 1, 'Найдите 3/4 от 60', '45', NULL, 'Сначала найдите 1/4', 0),
    (9, 'Алгебра', 1, 'Решите уравнение 3x + 5 = 20. Чему равен x?', '5', NULL, 'Перенесите 5 вправо', 0),
    (10, 'Геометрия', 1, 'Периметр квадрата 36 см. Найдите его площадь в см²', '81', NULL, 'Сторона равна 36 : 4', 0),
    (11, 'Логика', 1, 'Какое число лишнее: 2, 3, 5, 9, 11?', '9', '2;3;9;11', 'Остальные простые', 0),
    (12, 'Арифметика', 1, 'Сколько минут в 2,5 часах?', '150', NULL, NULL, 0),
    (13, 'Комбинаторика', 1, 'Сколько двузначных чисел можно составить из цифр 1, 2, 3, если цифры могут повторяться?', '9', NULL, '3 варианта на каждое место', 0),
    (14, 'Теория чисел', 1, 'Какое из чисел делится на 9?', '3456', '1234;2345;3456;4567', 'Признак делимости: сумма цифр', 0),
    (15, 'Арифметика', 1, 'Чему равно 2 в степени 10?', '1024', NULL, NULL, 0),
    (16, 'Логика', 1, 'Улитка ползёт по столбу высотой 10 м: днём поднимается на 3 м, ночью спускается на 2 м. На какой день она доберётся до верха?', '8', NULL, 'В последний день она не сползает', 0),
    (17, 'Геометрия', 1, 'Сколько граней у куба?', '6', '4;6;8;12', NULL, 0),
    (18, 'Теория чисел', 2, 'Последняя цифра числа 7 в степени 2026?', '9', NULL, 'Последние цифры повторяются через 4', 0),
    (19, 'Алгебра', 2, 'x + 1/x = 3. Найдите x² + 1/x²', '7', NULL, 'Возведите обе части в квадрат', 0),
    (20, 'Теория чисел', 2, 'Остаток от деления 2 в степени 100 на 7?', '2', NULL, '2³ = 8 даёт остаток 1', 0),
    (21, 'Комбинаторика', 2, 'Сколькими способами можно выбрать 2 дежурных из 10 учеников?', '45', NULL, '10 × 9, и каждую пару посчитали дважды', 0),
    (22, 'Геометрия', 2, 'Катеты прямоугольного треугольника 6 и 8. Найдите гипотенузу', '10', NULL, 'Теорема Пифагора', 0),
    (23, 'Алгебра', 2, 'Чему равна сумма чисел от 1 до 100?', '5050', NULL, 'Сложите первое с последним', 0),
    (24, 'Теория чисел', 2, 'НОД(84, 126) = ?', '42', '6;14;21;42', 'Разложите на простые множители', 0),
    (25, 'Комбинаторика', 2, 'Сколько разных слов можно составить, переставляя буквы слова «КОТ»?', '6', NULL, NULL, 0),
    (26, 'Геометрия', 2, 'Сумма углов выпуклого восьмиугольника в градусах?', '1080', NULL, '180 × (n − 2)', 0),
    (27, 'Алгебра', 2, 'Найдите x: 2 в степени x = 64', '6', NULL, NULL, 0),
    (28, 'Логика', 2, 'Сколько раз за сутки совпадают часовая и минутная стрелки?', '22', '12;22;23;24', 'За 12 часов на одно совпадение меньше, чем 12', 0),
    (29, 'Теория чисел', 2, 'Сколько делителей у числа 36?', '9', NULL, '36 = 2² × 3²', 0),
    (30, 'Алгебра', 2, 'Среднее арифметическое пяти чисел 12. Чему равна их сумма?', '60', NULL, NULL, 0),
    (31, 'Комбинаторика', 2, '6 человек пожали руки друг другу по одному разу. Сколько было рукопожатий?', '15', NULL, '6 × 5 : 2', 0),
    (32, 'Геометрия', 2, 'Каким будет треугольник со сторонами 3, 4, 5?', 'прямоугольный', 'остроугольный;прямоугольный;тупоугольный;равносторонний', 'Проверьте 3² + 4²', 0),
    (33, 'Алгебра', 2, 'Найдите 99² − 98²', '197', NULL, 'Разность квадратов', 0),
    (34, 'Теория чисел', 2, 'Наименьшее натуральное число, которое делится на 2, 3, 4, 5 и 6?', '60', NULL, NULL, 0),
    (35, 'Теория чисел', 3, 'Последняя цифра числа 3 в степени 2026?', '9', NULL, 'Цифры повторяются: 3, 9, 7, 1', 0),
    (36, 'Комбинаторика', 3, 'Сколько диагоналей у десятиугольника?', '35', NULL, 'Из каждой вершины 7 диагоналей', 0),
    (37, 'Алгебра', 3, 'a + b = 5, ab = 6. Найдите a² + b²', '13', NULL, '(a + b)² = a² + 2ab + b²', 0),
    (38, 'Комбинаторика', 3, 'Сколькими способами можно выбрать 3 книги из 7?', '35', NULL, '7 × 6 × 5 : 6', 0),
    (39, 'Теория чисел', 3, 'Сколькими нулями оканчивается число 100!?', '24', NULL, 'Считайте множители 5', 0),
    (40, 'Геометрия', 3, 'Площадь круга 49π. Найдите радиус', '7', NULL, 'S = πr²', 0),
    (41, 'Алгебра', 3, 'Найдите сумму корней уравнения x² − 7x + 10 = 0', '7', NULL, 'Теорема Виета', 0),
    (42, 'Логика', 3, 'В турнире каждый сыграл с каждым по одной партии, всего 28 партий. Сколько было участников?', '8', NULL, 'n(n − 1) : 2 = 28', 0),
    (43, 'Теория чисел', 3, 'Какое число простое?', '127', '91;111;119;127', 'Проверьте делимость на 3, 7, 11', 0),
    (44, 'Комбинаторика', 3, 'Сколько трёхзначных чисел, у которых все цифры разные?', '648', NULL, 'На первом месте не может быть 0', 0),
    (45, 'Алгебра', 3, 'Найдите x: log₂ x = 5', '32', NULL, NULL, 0),
    (46, 'Геометрия', 3, 'Стороны треугольника 13, 14, 15. Найдите его площадь', '84', NULL, 'Формула Герона', 0),
    (47, 'Теория чисел', 3, 'Найдите сумму цифр числа 2 в степени 10', '7', NULL, NULL, 0),
    (48, 'Алгебра', 3, 'Чему равно 1 + 3 + 5 + … + 19?', '100', '81;90;100;121', 'Сумма первых n нечётных равна n²', 0),
    (49, 'Комбинаторика', 3, 'Сколькими способами можно разложить 3 одинаковых шара по 2 разным коробкам?', '4', NULL, 'В первой коробке 0, 1, 2 или 3 шара', 0),
    (50, 'Логика', 3, 'Наименьшее число больше 1, которое при делении на 2, 3, 4, 5 и 6 даёт остаток 1?', '61', NULL, 'НОК + 1', 0),
    (51, 'Теория чисел', 1, 'Карточка: Последняя цифра степени', '-', NULL, NULL, 1),
    (52, 'Комбинаторика', 1, 'Карточка: Сочетания', '-', NULL, NULL, 1),
    (53, 'Геометрия', 1, 'Карточка: Теорема Пифагора', '-', NULL, NULL, 1),
    (54, 'Алгебра', 1, 'Карточка: Формула Виета', '-', NULL, NULL, 1),
    (55, 'Логика', 1, 'Карточка: Принцип Дирихле', '-', NULL, NULL, 1);

INSERT OR IGNORE INTO shop_items (id, kind, name, price_points, price_money) VALUES
    (1, 'pet', 'Такса', 300, NULL),
    (2, 'pet_wear', 'Шапка', 100, NULL),
    (3, 'premium', 'Премиум на 30 дней', NULL, 990),
    (4, 'hints', '5 подсказок', NULL, 290);

INSERT OR IGNORE INTO calendar_events (id, user_id, title, starts_on) VALUES
    (1, NULL, 'Школьный этап республиканской олимпиады', NULL),
    (2, NULL, 'Областной этап республиканской олимпиады', NULL),
    (3, NULL, 'Международная Жаутыковская олимпиада', NULL);
