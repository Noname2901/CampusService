"""CampusService интерфейс мәтіндерінің аудармалары (kk, ru).

Қолдану (репозиторий түбірінен, gettext орнатылған болуы керек):

    cd src && python ../manage.py makemessages -l kk -l ru -l en --no-obsolete --no-location
    python scripts/translations.py
    cd src && python ../manage.py compilemessages

Скрипт .po файлдарын толтырады. Аудармасы жоқ мәтін болса, қатемен тоқтайды —
NFR-10 бойынша аударылмаған мәтін саны 0 болуы керек.
Ағылшын тіліндегі мәтін msgid-тің өзі.
"""
import re
import sys
from pathlib import Path

LOCALE = Path(__file__).resolve().parent.parent / "src" / "locale"

# msgid -> (kk, ru)
T = {
    # 1-кезең
    "Nur University": ("«Нұр» университеті", "Университет «Нұр»"),
    "Skip to content": ("Негізгі мазмұнға өту", "Перейти к содержанию"),
    "Interface language": ("Интерфейс тілі", "Язык интерфейса"),
    "CampusService is a student project. Nur University is fictional.": (
        "CampusService — оқу жобасы. «Нұр» университеті ойдан шығарылған.",
        "CampusService — учебный проект. Университет «Нұр» вымышленный.",
    ),
    "Nur University · 7 campus buildings": ("«Нұр» университеті · 7 корпус", "Университет «Нұр» · 7 корпусов"),
    "Technical issues in classrooms, reported in one place": (
        "Аудиториядағы техникалық ақаулар туралы өтінімдер — бір жерде",
        "Заявки о технических неполадках в аудиториях — в одном месте",
    ),
    "CampusService helps students and teachers find a classroom and its equipment, send a request to the IT service and follow it until the problem is solved.": (
        "CampusService студенттер мен оқытушыларға аудитория мен жабдықты табуға, IT қызметіне өтінім жіберуге және мәселе шешілгенше оны бақылауға көмектеседі.",
        "CampusService помогает студентам и преподавателям найти аудиторию и оборудование, отправить заявку в IT-службу и следить за ней до решения проблемы.",
    ),
    "Registration and sign-in are available. Sending requests will be added in the next stage.": (
        "Тіркелу және жүйеге кіру қолжетімді. Өтінім беру келесі кезеңде қосылады.",
        "Регистрация и вход уже доступны. Подача заявок появится на следующем этапе.",
    ),
    "Go to my cabinet": ("Жеке кабинетке өту", "Перейти в личный кабинет"),
    "How it will work": ("Қалай жұмыс істейтін болады", "Как это будет работать"),
    "Find the building, the classroom and the equipment.": (
        "Корпусты, аудиторияны және жабдықты табасыз.",
        "Вы находите корпус, аудиторию и оборудование.",
    ),
    "Describe the problem and send a request.": ("Ақауды сипаттап, өтінім жібересіз.", "Описываете неполадку и отправляете заявку."),
    "The administrator assigns an IT specialist.": ("Әкімші IT маманын тағайындайды.", "Администратор назначает IT-специалиста."),
    "The specialist replies and marks the request as solved.": (
        "Маман жауап береді және өтінімді шешілді деп белгілейді.",
        "Специалист отвечает и отмечает заявку как решённую.",
    ),
    "You confirm the solution or reopen the request.": (
        "Сіз шешімді растайсыз немесе өтінімді қайта ашасыз.",
        "Вы подтверждаете решение или повторно открываете заявку.",
    ),
    # Есептік жазбалар және рөлдер
    "Accounts and roles": ("Есептік жазбалар және рөлдер", "Учётные записи и роли"),
    "This field is required.": ("Бұл өрісті толтыру міндетті.", "Это поле обязательно."),
    "The password must contain at least 8 characters.": (
        "Құпиясөзде кемінде 8 таңба болуы керек.",
        "Пароль должен содержать не менее 8 символов.",
    ),
    "This password is too common.": ("Бұл құпиясөз тым кең таралған.", "Этот пароль слишком распространён."),
    "The password cannot consist of digits only.": (
        "Құпиясөз тек цифрлардан тұра алмайды.",
        "Пароль не может состоять только из цифр.",
    ),
    "The password is too similar to your name or email.": (
        "Құпиясөз атыңызға немесе email-ге тым ұқсас.",
        "Пароль слишком похож на ваше имя или email.",
    ),
    "Email": ("Email", "Email"),
    "Enter a valid email address.": ("Дұрыс email мекенжайын енгізіңіз.", "Введите корректный адрес email."),
    "Password": ("Құпиясөз", "Пароль"),
    "Incorrect email or password.": ("Email немесе құпиясөз қате.", "Неверный email или пароль."),
    "First name": ("Аты", "Имя"),
    "Last name": ("Тегі", "Фамилия"),
    "At least 8 characters, not only digits.": ("Кемінде 8 таңба, тек цифрлар емес.", "Не менее 8 символов, не только цифры."),
    "Repeat the password": ("Құпиясөзді қайталаңыз", "Повторите пароль"),
    "An account with this email already exists.": (
        "Бұл email-мен тіркелген есептік жазба бар.",
        "Учётная запись с таким email уже существует.",
    ),
    "The passwords do not match.": ("Құпиясөздер сәйкес келмейді.", "Пароли не совпадают."),
    "This password is not allowed.": ("Бұл құпиясөзді қолдануға болмайды.", "Этот пароль использовать нельзя."),
    "Role": ("Рөл", "Роль"),
    "Student": ("Студент", "Студент"),
    "Teacher": ("Оқытушы", "Преподаватель"),
    "IT specialist": ("IT маманы", "IT-специалист"),
    "Administrator": ("Әкімші", "Администратор"),
    "profile": ("профиль", "профиль"),
    "profiles": ("профильдер", "профили"),
    "Empty when the change was made from the server command line.": (
        "Өзгеріс сервердің командалық жолынан жасалса, бос болады.",
        "Пусто, если изменение сделано из командной строки сервера.",
    ),
    "role change": ("рөл өзгерісі", "изменение роли"),
    "role changes": ("рөл өзгерістері", "изменения ролей"),
    "Registration complete. Your role is Student.": (
        "Тіркелу аяқталды. Сіздің рөліңіз — студент.",
        "Регистрация завершена. Ваша роль — студент.",
    ),
    "Choose a role from the list.": ("Рөлді тізімнен таңдаңыз.", "Выберите роль из списка."),
    "Role of %(name)s changed to: %(role)s.": (
        "%(name)s рөлі өзгертілді: %(role)s.",
        "Роль пользователя %(name)s изменена: %(role)s.",
    ),
    # Анықтамалықтар
    "Nur University directories": ("«Нұр» университетінің анықтамалықтары", "Справочники университета «Нұр»"),
    "name (Kazakh)": ("атауы (қазақша)", "название (на казахском)"),
    "name (Russian)": ("атауы (орысша)", "название (на русском)"),
    "name (English)": ("атауы (ағылшынша)", "название (на английском)"),
    "code": ("коды", "код"),
    "address": ("мекенжайы", "адрес"),
    "number of floors": ("қабаттар саны", "количество этажей"),
    "active": ("белсенді", "активно"),
    "building": ("корпус", "корпус"),
    "buildings": ("корпустар", "корпуса"),
    "Lecture hall": ("Дәрісхана", "Лекционная аудитория"),
    "Seminar room": ("Семинар бөлмесі", "Семинарская аудитория"),
    "Computer lab": ("Компьютерлік сынып", "Компьютерный класс"),
    "Laboratory": ("Зертхана", "Лаборатория"),
    "floor": ("қабат", "этаж"),
    "number": ("нөмірі", "номер"),
    "type": ("түрі", "тип"),
    "seats": ("орын саны", "количество мест"),
    "room": ("аудитория", "аудитория"),
    "rooms": ("аудиториялар", "аудитории"),
    "The building has only %(count)s floors.": (
        "Корпустағы қабаттар саны: %(count)s.",
        "Количество этажей в корпусе: %(count)s.",
    ),
    "label": ("белгісі", "обозначение"),
    "workstation": ("жұмыс орны", "рабочее место"),
    "workstations": ("жұмыс орындары", "рабочие места"),
    "Computer": ("Компьютер", "Компьютер"),
    "Monitor": ("Монитор", "Монитор"),
    "Projector": ("Проектор", "Проектор"),
    "Projection screen": ("Проекциялық экран", "Проекционный экран"),
    "Interactive board": ("Интерактивті тақта", "Интерактивная доска"),
    "Wi-Fi access point": ("Wi-Fi кіру нүктесі", "Точка доступа Wi-Fi"),
    "Speakers": ("Колонкалар", "Колонки"),
    "Microphone": ("Микрофон", "Микрофон"),
    "Printer": ("Принтер", "Принтер"),
    "Laboratory device": ("Зертхана құралы", "Лабораторный прибор"),
    "model": ("моделі", "модель"),
    "inventory number": ("инвентарлық нөмірі", "инвентарный номер"),
    "equipment": ("жабдық", "оборудование"),
    "The workstation belongs to another room.": (
        "Бұл жұмыс орны басқа аудиторияға тиесілі.",
        "Рабочее место относится к другой аудитории.",
    ),
    "order": ("реті", "порядок"),
    "issue category": ("ақау санаты", "категория неисправности"),
    "issue categories": ("ақау санаттары", "категории неисправностей"),
    # Беттер
    "Access denied": ("Қолжетімділік жоқ", "Доступ запрещён"),
    "Your role does not allow opening this page.": (
        "Сіздің рөліңіз бұл бетті ашуға рұқсат бермейді.",
        "Ваша роль не позволяет открыть эту страницу.",
    ),
    "Go to the home page": ("Басты бетке өту", "На главную страницу"),
    "Sign in or register": ("Кіру немесе тіркелу", "Вход или регистрация"),
    "Log in": ("Кіру", "Войти"),
    "Register": ("Тіркелу", "Регистрация"),
    "Log out": ("Шығу", "Выйти"),
    "Main menu": ("Негізгі мәзір", "Главное меню"),
    "My cabinet": ("Жеке кабинет", "Личный кабинет"),
    "Hello, %(name)s!": ("Сәлем, %(name)s!", "Здравствуйте, %(name)s!"),
    "Your role: %(role)s.": ("Сіздің рөліңіз: %(role)s.", "Ваша роль: %(role)s."),
    "Classrooms": ("Аудиториялар", "Аудитории"),
    "Find a classroom by building and floor and see its equipment.": (
        "Корпус пен қабат бойынша аудиторияны тауып, оның жабдығын көріңіз.",
        "Найдите аудиторию по корпусу и этажу и посмотрите её оборудование.",
    ),
    "My requests": ("Менің өтінімдерім", "Мои заявки"),
    "Sending requests will be added in the next stage.": (
        "Өтінім беру келесі кезеңде қосылады.",
        "Подача заявок появится на следующем этапе.",
    ),
    "My assigned requests": ("Маған тағайындалған өтінімдер", "Назначенные мне заявки"),
    "The request queue will be added in the next stage.": (
        "Өтінімдер кезегі келесі кезеңде қосылады.",
        "Очередь заявок появится на следующем этапе.",
    ),
    "Users and roles": ("Пайдаланушылар және рөлдер", "Пользователи и роли"),
    "Assign teacher, IT specialist and administrator roles.": (
        "Оқытушы, IT маманы және әкімші рөлдерін тағайындау.",
        "Назначение ролей преподавателя, IT-специалиста и администратора.",
    ),
    "Directories": ("Анықтамалықтар", "Справочники"),
    "Buildings, classrooms, equipment and issue categories.": (
        "Корпустар, аудиториялар, жабдық және ақау санаттары.",
        "Корпуса, аудитории, оборудование и категории неисправностей.",
    ),
    "Log in to CampusService": ("CampusService жүйесіне кіру", "Вход в CampusService"),
    "No account yet?": ("Есептік жазбаңыз жоқ па?", "Ещё нет учётной записи?"),
    "Create an account": ("Есептік жазба ашу", "Создание учётной записи"),
    "New accounts get the Student role. Teacher, IT specialist and administrator roles are assigned by an administrator.": (
        "Жаңа есептік жазбаға студент рөлі беріледі. Оқытушы, IT маманы және әкімші рөлдерін әкімші тағайындайды.",
        "Новой учётной записи назначается роль студента. Роли преподавателя, IT-специалиста и администратора назначает администратор.",
    ),
    "Already registered?": ("Тіркелгенсіз бе?", "Уже зарегистрированы?"),
    "Every new account is a student. Only an administrator can assign another role; each change is recorded in the audit log.": (
        "Әр жаңа есептік жазба — студент. Басқа рөлді тек әкімші тағайындай алады; әр өзгеріс аудит журналына жазылады.",
        "Каждая новая учётная запись — студент. Другую роль может назначить только администратор; каждое изменение записывается в журнал аудита.",
    ),
    "Search by name or email": ("Аты немесе email бойынша іздеу", "Поиск по имени или email"),
    "Search": ("Іздеу", "Найти"),
    "You cannot change your own role.": ("Өз рөліңізді өзгерте алмайсыз.", "Нельзя изменить собственную роль."),
    "Role of %(name)s": ("%(name)s рөлі", "Роль: %(name)s"),
    "Save": ("Сақтау", "Сохранить"),
    "No users found.": ("Пайдаланушылар табылмады.", "Пользователи не найдены."),
    "Pages": ("Беттер", "Страницы"),
    "Previous": ("Алдыңғы", "Назад"),
    "Next": ("Келесі", "Далее"),
    "Breadcrumbs": ("Навигация жолы", "Навигационная цепочка"),
    "Floor %(number)s": ("%(number)s-қабат", "Этаж %(number)s"),
    "Classroom %(code)s": ("%(code)s аудиториясы", "Аудитория %(code)s"),
    "Building": ("Корпус", "Корпус"),
    "Floor": ("Қабат", "Этаж"),
    "Type": ("Түрі", "Тип"),
    "Seats": ("Орын саны", "Количество мест"),
    "Classroom equipment": ("Аудитория жабдығы", "Оборудование аудитории"),
    "There are no computers in this classroom.": ("Бұл аудиторияда компьютер жоқ.", "В этой аудитории нет компьютеров."),
    "No equipment is registered.": ("Тіркелген жабдық жоқ.", "Оборудование не зарегистрировано."),
    "Find a classroom": ("Аудиторияны табу", "Поиск аудитории"),
    "Choose the building, then the floor, then the classroom.": (
        "Алдымен корпусты, содан кейін қабатты, соңында аудиторияны таңдаңыз.",
        "Выберите корпус, затем этаж, затем аудиторию.",
    ),
    "Choose a building": ("Корпусты таңдаңыз", "Выберите корпус"),
    "Choose a floor": ("Қабатты таңдаңыз", "Выберите этаж"),
    "Choose a building first": ("Алдымен корпусты таңдаңыз", "Сначала выберите корпус"),
    "Classroom": ("Аудитория", "Аудитория"),
    "Choose a classroom": ("Аудиторияны таңдаңыз", "Выберите аудиторию"),
    "Choose a floor first": ("Алдымен қабатты таңдаңыз", "Сначала выберите этаж"),
    "Open classroom": ("Аудиторияны ашу", "Открыть аудиторию"),
    "Start over": ("Басынан бастау", "Начать заново"),
    "Building %(code)s, floor %(number)s": ("%(code)s корпусы, %(number)s-қабат", "Корпус %(code)s, этаж %(number)s"),
}

# Көпше түрлері: msgid -> (kk [2 түр], ru [4 түр])
P = {
    "%(total)s workstation": (
        ["%(total)s жұмыс орны", "%(total)s жұмыс орны"],
        ["%(total)s рабочее место", "%(total)s рабочих места", "%(total)s рабочих мест", "%(total)s рабочих места"],
    ),
    "%(floors)s floor": (
        ["%(floors)s қабат", "%(floors)s қабат"],
        ["%(floors)s этаж", "%(floors)s этажа", "%(floors)s этажей", "%(floors)s этажа"],
    ),
    "%(seats)s seat": (
        ["%(seats)s орын", "%(seats)s орын"],
        ["%(seats)s место", "%(seats)s места", "%(seats)s мест", "%(seats)s места"],
    ),
}

PLURAL_FORMS = {
    "kk": "nplurals=2; plural=(n!=1);",
    "ru": "nplurals=4; plural=(n%10==1 && n%100!=11 ? 0 : n%10>=2 && n%10<=4 && (n%100<12 || n%100>14) ? 1 : n%10==0 || (n%10>=5 && n%10<=9) || (n%100>=11 && n%100<=14)? 2 : 3);",
    "en": "nplurals=2; plural=(n != 1);",
}


def quote(text):
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def unquote(raw):
    return "".join(re.findall(r'"(.*)"', raw)).replace('\\"', '"').replace("\\\\", "\\")


def header(lang):
    fields = [
        "Project-Id-Version: CampusService",
        f"Language: {lang}",
        "MIME-Version: 1.0",
        "Content-Type: text/plain; charset=UTF-8",
        "Content-Transfer-Encoding: 8bit",
        f"Plural-Forms: {PLURAL_FORMS[lang]}",
    ]
    lines = [
        "# CampusService интерфейс мәтіндері. scripts/translations.py арқылы толтырылады.",
        "#",
        'msgid ""',
        'msgstr ""',
    ]
    return "\n".join(lines + ['"' + field + '\\n"' for field in fields])


def fill(lang):
    path = LOCALE / lang / "LC_MESSAGES" / "django.po"
    blocks = path.read_text(encoding="utf-8").strip().split("\n\n")
    out = [header(lang)]
    missing = []
    for block in blocks:
        parts = dict(
            (key, unquote(raw))
            for key, raw in re.findall(r'^(msgid|msgid_plural|msgstr(?:\[\d+\])?) ((?:".*"\n?)+)', block, re.M)
        )
        msgid = parts.get("msgid", "")
        if not msgid:
            continue
        comments = [line for line in block.splitlines() if line.startswith("#") and "fuzzy" not in line]
        lines = list(comments)
        if "msgid_plural" in parts:
            plural = parts["msgid_plural"]
            if lang == "en":
                forms = [msgid, plural]
            elif msgid in P:
                forms = P[msgid][0 if lang == "kk" else 1]
            else:
                missing.append(msgid)
                continue
            lines += [f"msgid {quote(msgid)}", f"msgid_plural {quote(plural)}"]
            lines += [f"msgstr[{i}] {quote(form)}" for i, form in enumerate(forms)]
        else:
            if lang == "en":
                text = msgid
            elif msgid in T:
                text = T[msgid][0 if lang == "kk" else 1]
            else:
                missing.append(msgid)
                continue
            if "python-format" in block:
                for name in re.findall(r"%\((\w+)\)s", msgid):
                    if f"%({name})s" not in text:
                        sys.exit(f"{lang}: placeholder %({name})s lost in: {msgid}")
            lines += [f"msgid {quote(msgid)}", f"msgstr {quote(text)}"]
        out.append("\n".join(lines))
    path.write_text("\n\n".join(out) + "\n", encoding="utf-8")
    return missing


def main():
    problems = {lang: fill(lang) for lang in ("kk", "ru", "en")}
    problems = {lang: items for lang, items in problems.items() if items}
    if problems:
        for lang, items in problems.items():
            for msgid in items:
                print(f"[{lang}] no translation: {msgid}", file=sys.stderr)
        sys.exit(1)
    print("kk, ru, en: all messages translated")


if __name__ == "__main__":
    main()
