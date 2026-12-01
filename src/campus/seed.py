"""«Нұр» университетінің ойдан шығарылған анықтамалық деректері.

Деректер миграция арқылы жүктеледі (`campus/migrations/0002_seed_nur.py`).
Функция қайта іске қосылғанда көшірме жасамайды.
"""

BUILDINGS = [
    # code, kk, ru, en, floors, address
    ("A", "Бас корпус", "Главный корпус", "Main Building", 5, "Университет көшесі, 1"),
    ("B", "Инженерлік корпус", "Инженерный корпус", "Engineering Building", 4, "Университет көшесі, 3"),
    ("C", "IT корпусы", "IT-корпус", "IT Building", 3, "Университет көшесі, 5"),
    ("D", "Гуманитарлық корпус", "Гуманитарный корпус", "Humanities Building", 6, "Абай көшесі, 12"),
    ("E", "Жаратылыстану корпусы", "Естественно-научный корпус", "Natural Sciences Building", 3, "Абай көшесі, 14"),
    ("F", "Кітапхана корпусы", "Библиотечный корпус", "Library Building", 2, "Абай көшесі, 16"),
    ("G", "Студенттер орталығы", "Студенческий центр", "Student Centre", 1, "Жастар көшесі, 2"),
]

# Жабдық жиынтықтары. Дәрісханада компьютер жоқ.
PROFILES = {
    "lecture": ["projector", "screen", "speakers", "microphone", "access_point"],
    "seminar": ["projector", "screen", "access_point"],
    "seminar_board": ["interactive_board", "access_point"],
    "laboratory": ["lab_device", "lab_device", "projector", "access_point"],
    "computer_lab": ["projector", "screen", "printer", "access_point"],
}

ROOMS = [
    # building, floor, number, type, seats, profile, workstations
    ("A", 1, "101", "lecture", 120, "lecture", 0),
    ("A", 1, "105", "seminar", 30, "seminar", 0),
    ("A", 2, "203", "lecture", 80, "lecture", 0),
    ("A", 2, "210", "seminar", 25, "seminar_board", 0),
    ("A", 3, "301", "seminar", 30, "seminar", 0),
    ("A", 4, "402", "lecture", 60, "lecture", 0),
    ("A", 5, "501", "seminar", 20, "seminar_board", 0),
    ("B", 1, "101", "laboratory", 20, "laboratory", 0),
    ("B", 2, "204", "computer_lab", 12, "computer_lab", 12),
    ("B", 3, "305", "seminar", 30, "seminar", 0),
    ("B", 4, "401", "lecture", 90, "lecture", 0),
    ("C", 1, "101", "computer_lab", 16, "computer_lab", 16),
    ("C", 1, "102", "computer_lab", 10, "computer_lab", 10),
    ("C", 2, "201", "seminar", 24, "seminar_board", 0),
    ("C", 3, "301", "lecture", 100, "lecture", 0),
    ("D", 1, "110", "lecture", 150, "lecture", 0),
    ("D", 2, "214", "seminar", 25, "seminar", 0),
    ("D", 3, "320", "seminar", 25, "seminar", 0),
    ("D", 4, "418", "seminar", 20, "seminar_board", 0),
    ("D", 5, "512", "lecture", 70, "lecture", 0),
    ("D", 6, "601", "seminar", 30, "seminar", 0),
    ("E", 1, "105", "laboratory", 18, "laboratory", 0),
    ("E", 2, "210", "laboratory", 16, "laboratory", 0),
    ("E", 3, "301", "lecture", 80, "lecture", 0),
    ("F", 1, "101", "computer_lab", 8, "computer_lab", 8),
    ("F", 2, "201", "seminar", 40, "seminar", 0),
    ("G", 1, "101", "lecture", 300, "lecture", 0),
    ("G", 1, "115", "seminar", 20, "seminar", 0),
]

CATEGORIES = [
    ("computer", "Компьютер және бағдарламалар", "Компьютеры и программы", "Computers and software"),
    ("projector", "Проектор және экран", "Проектор и экран", "Projector and screen"),
    ("network", "Желі және интернет", "Сеть и интернет", "Network and internet"),
    ("audio", "Дыбыс жабдығы", "Звуковое оборудование", "Audio equipment"),
    ("printer", "Принтер және сканер", "Принтер и сканер", "Printer and scanner"),
    ("other", "Басқа", "Другое", "Other"),
]

TYPE_CODES = {
    "computer": "PC",
    "monitor": "MON",
    "projector": "PRJ",
    "screen": "SCR",
    "interactive_board": "IBD",
    "access_point": "WAP",
    "speakers": "SPK",
    "microphone": "MIC",
    "printer": "PRN",
    "lab_device": "LAB",
}


def seed(Building, Room, Workstation, Equipment, IssueCategory):
    buildings = {}
    for code, kk, ru, en, floors, address in BUILDINGS:
        buildings[code], _ = Building.objects.update_or_create(
            code=code,
            defaults={"name_kk": kk, "name_ru": ru, "name_en": en, "floors_count": floors, "address": address},
        )

    for building_code, floor, number, room_type, seats, profile, workstations in ROOMS:
        room, _ = Room.objects.update_or_create(
            building=buildings[building_code],
            number=number,
            defaults={"floor": floor, "room_type": room_type, "capacity": seats},
        )
        prefix = f"NUR-{building_code}{number}"
        counters = {}
        for equipment_type in PROFILES[profile]:
            counters[equipment_type] = counters.get(equipment_type, 0) + 1
            inventory = f"{prefix}-{TYPE_CODES[equipment_type]}{counters[equipment_type]:02d}"
            Equipment.objects.update_or_create(
                inventory_number=inventory,
                defaults={"room": room, "workstation": None, "equipment_type": equipment_type},
            )
        for index in range(1, workstations + 1):
            label = f"PC-{index:02d}"
            workstation, _ = Workstation.objects.get_or_create(room=room, label=label)
            for equipment_type in ("computer", "monitor"):
                Equipment.objects.update_or_create(
                    inventory_number=f"{prefix}-{label.replace('-', '')}-{TYPE_CODES[equipment_type]}",
                    defaults={"room": room, "workstation": workstation, "equipment_type": equipment_type},
                )

    for order, (code, kk, ru, en) in enumerate(CATEGORIES, start=1):
        IssueCategory.objects.update_or_create(
            code=code,
            defaults={"name_kk": kk, "name_ru": ru, "name_en": en, "sort_order": order},
        )
