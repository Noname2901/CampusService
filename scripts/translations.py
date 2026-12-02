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
    # 3-кезең: өтінімдер
    'Notifications': ('Хабарламалар', 'Уведомления'),
    'Registration and status changes of requests.': ('Өтінімдердің тіркелуі және мәртебесінің өзгеруі.', 'Регистрация заявок и изменение их статуса.'),
    'Report a problem': ('Ақау туралы хабарлау', 'Сообщить о проблеме'),
    'Choose the classroom and describe what does not work.': ('Аудиторияны таңдап, не істемейтінін сипаттаңыз.', 'Выберите аудиторию и опишите, что не работает.'),
    'Statuses, history and solutions of your requests.': ('Өтінімдеріңіздің мәртебесі, тарихы және шешімдері.', 'Статусы, история и решения ваших заявок.'),
    'Requests the administrator assigned to you.': ('Әкімші сізге тағайындаған өтінімдер.', 'Заявки, которые администратор назначил вам.'),
    'Request queue': ('Өтінімдер кезегі', 'Очередь заявок'),
    'All requests with filters.': ('Сүзгілері бар барлық өтінімдер.', 'Все заявки с фильтрами.'),
    'Find new requests and assign IT specialists.': ('Жаңа өтінімдерді тауып, IT мамандарын тағайындаңыз.', 'Найдите новые заявки и назначьте IT-специалистов.'),
    'Report': ('Есеп', 'Отчёт'),
    'Requests by status and specialist for a period.': ('Кезең бойынша мәртебелер мен мамандар бөлінісіндегі өтінімдер.', 'Заявки по статусам и специалистам за период.'),
    'Report a problem in this classroom': ('Осы аудиториядағы ақау туралы хабарлау', 'Сообщить о проблеме в этой аудитории'),
    'Choose the place, the problem type and describe what happened. You will get a request number right away.': ('Орынды, ақау түрін таңдап, не болғанын сипаттаңыз. Өтінім нөмірі бірден беріледі.', 'Выберите место и тип неисправности и опишите, что случилось. Номер заявки вы получите сразу.'),
    'Where is the problem?': ('Ақау қай жерде?', 'Где неисправность?'),
    'Update the lists': ('Тізімдерді жаңарту', 'Обновить списки'),
    'Send request': ('Өтінімді жіберу', 'Отправить заявку'),
    'Workstation': ('Жұмыс орны', 'Рабочее место'),
    'Problem type': ('Ақау түрі', 'Тип неисправности'),
    'Description': ('Сипаттама', 'Описание'),
    'Choose a classroom.': ('Аудиторияны таңдаңыз.', 'Выберите аудиторию.'),
    'Not a specific workstation': ('Нақты жұмыс орны емес', 'Не конкретное рабочее место'),
    'Choose a workstation from the list.': ('Жұмыс орнын тізімнен таңдаңыз.', 'Выберите рабочее место из списка.'),
    'Choose a problem type': ('Ақау түрін таңдаңыз', 'Выберите тип неисправности'),
    'What exactly does not work? Up to 2000 characters.': ('Нақты не істемейді? 2000 таңбаға дейін.', 'Что именно не работает? До 2000 символов.'),
    'Describe the problem.': ('Ақауды сипаттаңыз.', 'Опишите неисправность.'),
    'The workstation does not belong to the chosen classroom.': ('Бұл жұмыс орны таңдалған аудиторияға жатпайды.', 'Рабочее место не относится к выбранной аудитории.'),
    'Choose an active classroom and category.': ('Белсенді аудитория мен санатты таңдаңыз.', 'Выберите активную аудиторию и категорию.'),
    'The text is too long.': ('Мәтін тым ұзын.', 'Текст слишком длинный.'),
    'Request %(number)s is registered. Status: %(status)s.': ('Өтінім %(number)s тіркелді. Мәртебесі: %(status)s.', 'Заявка %(number)s зарегистрирована. Статус: %(status)s.'),
    'You have not sent any requests yet.': ('Сіз әлі өтінім жібермегенсіз.', 'Вы ещё не отправляли заявок.'),
    'Number': ('Нөмірі', 'Номер'),
    'Author': ('Автор', 'Автор'),
    'Assignee': ('Жауапты', 'Ответственный'),
    'Not assigned': ('Тағайындалмаған', 'Не назначен'),
    'Created': ('Тіркелген уақыты', 'Создана'),
    'Status': ('Мәртебе', 'Статус'),
    'The oldest new requests are shown first.': ('Алдымен ең ескі жаңа өтінімдер көрсетіледі.', 'Сначала показаны самые старые новые заявки.'),
    'Filters': ('Сүзгілер', 'Фильтры'),
    'Apply filters': ('Сүзгілерді қолдану', 'Применить фильтры'),
    'Clear filters': ('Сүзгілерді тазалау', 'Сбросить фильтры'),
    'No requests match the selected filters.': ('Таңдалған сүзгілерге сәйкес өтінім жоқ.', 'Нет заявок, подходящих под выбранные фильтры.'),
    'The queue is empty.': ('Кезек бос.', 'Очередь пуста.'),
    'Request number': ('Өтінім нөмірі', 'Номер заявки'),
    'All': ('Барлығы', 'Все'),
    'Request %(number)s': ('%(number)s өтінімі', 'Заявка %(number)s'),
    'Request details': ('Өтінім мәліметтері', 'Сведения о заявке'),
    'Solution': ('Шешім', 'Решение'),
    'Actions': ('Әрекеттер', 'Действия'),
    'IT specialist': ('IT маманы', 'IT-специалист'),
    'Reassign': ('Қайта тағайындау', 'Переназначить'),
    'Assign': ('Тағайындау', 'Назначить'),
    'Choose a specialist': ('Маманды таңдаңыз', 'Выберите специалиста'),
    'Choose an active IT specialist.': ('Белсенді IT маманын таңдаңыз.', 'Выберите активного IT-специалиста.'),
    'Take into work': ('Жұмысқа алу', 'Взять в работу'),
    'What was done?': ('Не істелді?', 'Что сделано?'),
    'Mark as solved': ('Шешілді деп белгілеу', 'Отметить как решённую'),
    'Is the problem solved? Confirm to close the request.': ('Мәселе шешілді ме? Өтінімді жабу үшін растаңыз.', 'Проблема решена? Подтвердите, чтобы закрыть заявку.'),
    'Confirm and close': ('Растау және жабу', 'Подтвердить и закрыть'),
    'The problem remains — why?': ('Мәселе қалды ма — себебі неде?', 'Проблема осталась — почему?'),
    'Return to work': ('Қайта жұмысқа қайтару', 'Вернуть в работу'),
    'Comments': ('Түсініктемелер', 'Комментарии'),
    'No comments yet.': ('Түсініктеме әлі жоқ.', 'Комментариев пока нет.'),
    'Add a comment': ('Түсініктеме қосу', 'Добавить комментарий'),
    'Send comment': ('Түсініктемені жіберу', 'Отправить комментарий'),
    'History': ('Тарих', 'История'),
    'Request created': ('Өтінім жасалды', 'Заявка создана'),
    'Assigned to %(name)s': ('Тағайындалды: %(name)s', 'Назначена: %(name)s'),
    'Returned to work': ('Қайта жұмысқа қайтарылды', 'Возвращена в работу'),
    'Status changed': ('Мәртебе өзгерді', 'Статус изменён'),
    'Specialist assigned': ('Маман тағайындалды', 'Назначен специалист'),
    'New': ('Жаңа', 'Новая'),
    'Assigned': ('Тағайындалды', 'Назначена'),
    'In progress': ('Жұмыста', 'В работе'),
    'Solved': ('Шешілді', 'Решена'),
    'Closed': ('Жабылды', 'Закрыта'),
    'A specialist can be assigned only to a new or assigned request.': ('Маманды тек жаңа немесе тағайындалған өтінімге беруге болады.', 'Специалиста можно назначить только на новую или назначенную заявку.'),
    'This specialist is already assigned.': ('Бұл маман тағайындалып қойған.', 'Этот специалист уже назначен.'),
    'Only an assigned request can be taken into work.': ('Жұмысқа тек тағайындалған өтінімді алуға болады.', 'В работу можно взять только назначенную заявку.'),
    'Only a request in progress can be marked as solved.': ('Шешілді деп тек жұмыстағы өтінімді белгілеуге болады.', 'Решённой можно отметить только заявку в работе.'),
    'Describe the solution.': ('Шешімді сипаттаңыз.', 'Опишите решение.'),
    'Only a solved request can be confirmed and closed.': ('Тек шешілген өтінімді растап, жабуға болады.', 'Подтвердить и закрыть можно только решённую заявку.'),
    'Only a solved request can be returned to work.': ('Қайта жұмысқа тек шешілген өтінімді қайтаруға болады.', 'Вернуть в работу можно только решённую заявку.'),
    'Explain why the problem is not solved.': ('Мәселе неге шешілмегенін жазыңыз.', 'Напишите, почему проблема не решена.'),
    'Comments cannot be added to a closed request.': ('Жабылған өтінімге түсініктеме қосуға болмайды.', 'К закрытой заявке нельзя добавить комментарий.'),
    'The comment is empty.': ('Түсініктеме бос.', 'Комментарий пустой.'),
    'The specialist is assigned.': ('Маман тағайындалды.', 'Специалист назначен.'),
    'The request is in progress.': ('Өтінім жұмысқа алынды.', 'Заявка взята в работу.'),
    'The request is marked as solved.': ('Өтінім шешілді деп белгіленді.', 'Заявка отмечена как решённая.'),
    'Thank you! The request is closed.': ('Рақмет! Өтінім жабылды.', 'Спасибо! Заявка закрыта.'),
    'The request is returned to work.': ('Өтінім қайта жұмысқа қайтарылды.', 'Заявка возвращена в работу.'),
    'The comment is added.': ('Түсініктеме қосылды.', 'Комментарий добавлен.'),
    'Mark all as read': ('Барлығын оқылды деп белгілеу', 'Отметить все как прочитанные'),
    'Request %(number)s is assigned to you.': ('Сізге %(number)s өтінімі тағайындалды.', 'Вам назначена заявка %(number)s.'),
    'Request %(number)s is returned to work by the author.': ('Өтінім %(number)s автордың шешімімен қайта жұмысқа қайтарылды.', 'Автор вернул заявку %(number)s в работу.'),
    'New comment on request %(number)s.': ('%(number)s өтініміне жаңа түсініктеме.', 'Новый комментарий к заявке %(number)s.'),
    'Request %(number)s: new status — %(status)s.': ('Өтінім %(number)s: жаңа мәртебе — %(status)s.', 'Заявка %(number)s: новый статус — %(status)s.'),
    'Unread': ('Оқылмаған', 'Непрочитано'),
    'No notifications yet.': ('Хабарлама әлі жоқ.', 'Уведомлений пока нет.'),
    'Request registered': ('Өтінім тіркелді', 'Заявка зарегистрирована'),
    'Assigned to you': ('Сізге тағайындалды', 'Назначена вам'),
    'New comment': ('Жаңа түсініктеме', 'Новый комментарий'),
    'Basic report': ('Базалық есеп', 'Базовый отчёт'),
    'Requests registered in the selected period. All figures are calculated from the database.': ('Таңдалған кезеңде тіркелген өтінімдер. Барлық көрсеткіштер дерекқордан есептеледі.', 'Заявки, зарегистрированные за выбранный период. Все показатели рассчитываются по базе данных.'),
    'From': ('Басталуы', 'С'),
    'To': ('Аяқталуы', 'По'),
    'Enter a valid date.': ('Дұрыс күнді енгізіңіз.', 'Введите корректную дату.'),
    'The end date cannot be earlier than the start date.': ('Аяқталу күні басталу күнінен бұрын болмауы керек.', 'Дата окончания не может быть раньше даты начала.'),
    'Show report': ('Есепті көрсету', 'Показать отчёт'),
    'Total requests': ('Барлық өтінімдер', 'Всего заявок'),
    'Closed requests': ('Жабылған өтінімдер', 'Закрытые заявки'),
    'Average time to assign': ('Тағайындаудың орташа уақыты', 'Среднее время назначения'),
    'No data': ('Дерек жоқ', 'Нет данных'),
    '%(minutes)s min': ('%(minutes)s мин', '%(minutes)s мин'),
    'Average time to assign = assignment time minus registration time, only for requests with a specialist. It is calendar time, not active work time.': ('Тағайындаудың орташа уақыты = тағайындалған уақыт минус тіркелген уақыт, тек маман тағайындалған өтінімдер бойынша. Бұл күнтізбелік уақыт, белсенді жұмыс уақыты емес.', 'Среднее время назначения = время назначения минус время регистрации, только по заявкам с назначенным специалистом. Это календарное время, а не время активной работы.'),
    'By status': ('Мәртебелер бойынша', 'По статусам'),
    'Requests': ('Өтінімдер', 'Заявки'),
    'By specialist': ('Мамандар бойынша', 'По специалистам'),
    'Total': ('Барлығы', 'Всего'),
    'Open': ('Ашық', 'Открытые'),
    'author': ('автор', 'автор'),
    'category': ('санат', 'категория'),
    'description': ('сипаттама', 'описание'),
    'status': ('мәртебе', 'статус'),
    'assignee': ('жауапты', 'ответственный'),
    'solution': ('шешім', 'решение'),
    'created': ('жасалған уақыты', 'создана'),
    'assigned': ('тағайындалған уақыты', 'назначена'),
    'work started': ('жұмыс басталған уақыты', 'начало работы'),
    'solved': ('шешілген уақыты', 'решена'),
    'closed': ('жабылған уақыты', 'закрыта'),
    'updated': ('жаңартылған уақыты', 'обновлена'),
    'request': ('өтінім', 'заявка'),
    'requests': ('өтінімдер', 'заявки'),
    'history entry': ('тарих жазбасы', 'запись истории'),
    'history': ('тарих', 'история'),
    'comment': ('түсініктеме', 'комментарий'),
    'comments': ('түсініктемелер', 'комментарии'),
    'notification': ('хабарлама', 'уведомление'),
    'notifications': ('хабарламалар', 'уведомления'),
    # 4-кезең
    "login throttle": ("кіру әрекеттерін шектеу", "ограничение попыток входа"),
    "login throttles": ("кіру әрекеттерін шектеу", "ограничения попыток входа"),
    # Редизайн: қабық, кабинет, кезек
    'Waiting for a specialist': ('Маман тағайындауды күтуде', 'Ждут назначения специалиста'),
    'Open the request queue': ('Өтінімдер кезегін ашу', 'Открыть очередь заявок'),
    'New today': ('Бүгін жаңа', 'Новые сегодня'),
    'In work': ('Орындалуда', 'Выполняются'),
    'Waiting for the author': ('Автордың растауын күтуде', 'Ждут подтверждения автора'),
    'Waiting for assignment': ('Тағайындауды күтетін өтінімдер', 'Ждут назначения'),
    'Every request has a specialist.': ('Барлық өтінімге маман тағайындалған.', 'У всех заявок есть ответственный.'),
    'Latest requests': ('Соңғы өтінімдер', 'Последние заявки'),
    'No requests yet.': ('Әзірге өтінім жоқ.', 'Заявок пока нет.'),
    'View classrooms': ('Аудиторияларды қарау', 'Посмотреть аудитории'),
    'Administration': ('Басқару', 'Администрирование'),
    'Assigned to me': ('Маған тағайындалған', 'Назначены мне'),
    'My requests in the queue': ('Кезектегі менің өтінімдерім', 'Мои заявки в очереди'),
    'To take into work': ('Жұмысқа алу керек', 'Взять в работу'),
    'New in the queue': ('Кезектегі жаңа', 'Новые в очереди'),
    'No open requests are assigned to you.': ('Сізге тағайындалған ашық өтінім жоқ.', 'Открытых заявок, назначенных вам, нет.'),
    'Something does not work in a classroom?': ('Аудиторияда бірдеңе істемей тұр ма?', 'В аудитории что-то не работает?'),
    'Choose the classroom, describe the problem and get a request number right away.': ('Аудиторияны таңдап, ақауды сипаттаңыз — өтінім нөмірі бірден беріледі.', 'Выберите аудиторию и опишите проблему — номер заявки вы получите сразу.'),
    'Waiting for your confirmation': ('Растауыңызды күтуде', 'Ждут вашего подтверждения'),
    'Check the solution': ('Шешімді тексеріңіз', 'Проверьте решение'),
    'The specialist marked these requests as solved. Confirm the result or return the request to work.': ('Маман бұл өтінімдерді шешілді деп белгіледі. Нәтижені растаңыз немесе өтінімді қайта жұмысқа қайтарыңыз.', 'Специалист отметил эти заявки как решённые. Подтвердите результат или верните заявку в работу.'),
    'No other requests.': ('Басқа өтінім жоқ.', 'Других заявок нет.'),
    'Close menu': ('Мәзірді жабу', 'Закрыть меню'),
    'Open menu': ('Мәзірді ашу', 'Открыть меню'),
    'Profile': ('Профиль', 'Профиль'),
    'Queues': ('Кезектер', 'Очереди'),
    'All requests': ('Барлық өтінімдер', 'Все заявки'),
    'Request': ('Өтінім', 'Заявка'),
    'Waiting': ('Күтуде', 'Ожидает'),
    '%(n)s min': ('%(n)s мин', '%(n)s мин'),
    '%(n)s h': ('%(n)s сағ', '%(n)s ч'),
    '%(n)s d': ('%(n)s күн', '%(n)s дн.'),
    # 5-кезең: аудитория паспорты және QR
    'Scan to report a problem in this classroom': ('Осы аудиториядағы ақау туралы хабарлау үшін сканерлеңіз', 'Отсканируйте, чтобы сообщить о проблеме в этой аудитории'),
    'Classroom passport': ('Аудитория паспорты', 'Паспорт аудитории'),
    'Requests for this classroom': ('Осы аудиторияның өтінімдері', 'Заявки по этой аудитории'),
    'Open requests': ('Ашық өтінімдер', 'Открытые заявки'),
    'Workstations (computer and monitor)': ('Жұмыс орындары (компьютер және монитор)', 'Рабочие места (компьютер и монитор)'),
    'This public page shows only information about the classroom and the total number of open requests.': ('Бұл жалпыға ашық бетте тек аудитория туралы мәліметтер мен ашық өтінімдердің жалпы саны көрсетіледі.', 'На этой общедоступной странице показаны только сведения об аудитории и общее число открытых заявок.'),
    'Print the QR sign': ('QR тақтайшаны басып шығару', 'Распечатать табличку с QR'),
    'Inventory numbers': ('Инвентарлық нөмірлер', 'Инвентарные номера'),
    'QR sign': ('QR тақтайша', 'Табличка с QR'),
    'Print': ('Басып шығару', 'Печать'),
    'QR code to the classroom passport': ('Аудитория паспортына апаратын QR код', 'QR-код на паспорт аудитории'),
    'Classroom selected: %(code)s. Choose the problem type and describe what happened.': ('%(code)s аудиториясы таңдалды. Ақау түрін таңдап, не болғанын сипаттаңыз.', 'Выбрана аудитория %(code)s. Выберите тип неисправности и опишите, что случилось.'),
    # 6-кезең: дедлайндар және email
    'Delete the deadline': ('Дедлайнды жою', 'Удаление дедлайна'),
    'Delete «%(title)s» (%(time)s)? Its reminder will not be sent.': ('«%(title)s» (%(time)s) жойылсын ба? Оның еске салғышы жіберілмейді.', 'Удалить «%(title)s» (%(time)s)? Напоминание по нему не будет отправлено.'),
    'Delete': ('Жою', 'Удалить'),
    'Cancel': ('Болдырмау', 'Отмена'),
    'Add a deadline': ('Дедлайн қосу', 'Добавить дедлайн'),
    'Edit the deadline': ('Дедлайнды өзгерту', 'Изменение дедлайна'),
    'My deadlines': ('Менің дедлайндарым', 'Мои дедлайны'),
    'The reminder is sent to %(email)s. If you move or delete the deadline, the old reminder is cancelled.': ('Еске салғыш %(email)s мекенжайына жіберіледі. Дедлайнды ауыстырсаңыз не жойсаңыз, ескі еске салғыш болдырылмайды.', 'Напоминание придёт на %(email)s. Если перенести или удалить дедлайн, старое напоминание отменяется.'),
    'Reminder sent (%(time)s)': ('Еске салғыш жіберілді (%(time)s)', 'Напоминание отправлено (%(time)s)'),
    'Reminder could not be sent': ('Еске салғышты жіберу мүмкін болмады', 'Напоминание не удалось отправить'),
    'Reminder cancelled': ('Еске салғыш болдырылмады', 'Напоминание отменено'),
    'Email reminder at %(time)s': ('Email еске салғыш: %(time)s', 'Напоминание на email: %(time)s'),
    'No reminder': ('Еске салғышсыз', 'Без напоминания'),
    'Edit': ('Өзгерту', 'Изменить'),
    'Only you can see your deadlines. Times are shown in Asia/Almaty.': ('Дедлайндарыңызды тек сіз көресіз. Уақыт Asia/Almaty бойынша көрсетілген.', 'Ваши дедлайны видите только вы. Время указано по Asia/Almaty.'),
    'Upcoming': ('Алдағы', 'Предстоящие'),
    'No upcoming deadlines.': ('Алдағы дедлайн жоқ.', 'Предстоящих дедлайнов нет.'),
    'Past': ('Өткен', 'Прошедшие'),
    'Reminder about your deadline «%(title)s».': ('«%(title)s» дедлайныңыз туралы еске салу.', 'Напоминание о вашем дедлайне «%(title)s».'),
    'Due': ('Мерзімі', 'Срок'),
    '[CampusService] Reminder: %(title)s': ('[CampusService] Еске салу: %(title)s', '[CampusService] Напоминание: %(title)s'),
    'Request %(number)s in classroom %(room)s is assigned to you.': ('%(room)s аудиториясындағы %(number)s өтінімі сізге тағайындалды.', 'Вам назначена заявка %(number)s в аудитории %(room)s.'),
    'Open the request': ('Өтінімді ашу', 'Открыть заявку'),
    'The link opens after signing in; CampusService access rules apply.': ('Сілтеме жүйеге кіргеннен кейін ашылады; CampusService қолжетімділік ережелері әрекет етеді.', 'Ссылка откроется после входа; действуют правила доступа CampusService.'),
    '[CampusService] Request %(number)s is assigned to you — %(room)s': ('[CampusService] %(number)s өтінімі сізге тағайындалды — %(room)s', '[CampusService] Вам назначена заявка %(number)s — %(room)s'),
    'A new request %(number)s was sent for classroom %(room)s.': ('%(room)s аудиториясы бойынша жаңа %(number)s өтінімі жіберілді.', 'Поступила новая заявка %(number)s по аудитории %(room)s.'),
    '[CampusService] New request %(number)s — %(room)s': ('[CampusService] Жаңа өтінім %(number)s — %(room)s', '[CampusService] Новая заявка %(number)s — %(room)s'),
    'Personal deadlines': ('Жеке дедлайндар', 'Личные дедлайны'),
    'Due date and time': ('Мерзімі (күні мен уақыты)', 'Срок (дата и время)'),
    'Time zone: Asia/Almaty (UTC+5).': ('Уақыт белдеуі: Asia/Almaty (UTC+5).', 'Часовой пояс: Asia/Almaty (UTC+5).'),
    'Enter a valid date and time.': ('Дұрыс күн мен уақытты енгізіңіз.', 'Введите корректные дату и время.'),
    'Email reminder': ('Email еске салғыш', 'Напоминание на email'),
    'Title': ('Атауы', 'Название'),
    'Choose a time in the future.': ('Болашақтағы уақытты таңдаңыз.', 'Выберите время в будущем.'),
    'The reminder time has already passed. Choose a shorter interval or no reminder.': ('Еске салу уақыты өтіп кетті. Қысқарақ аралықты таңдаңыз немесе еске салғышсыз қалдырыңыз.', 'Время напоминания уже прошло. Выберите интервал короче или без напоминания.'),
    'At the due time': ('Мерзім келгенде', 'В момент срока'),
    '15 minutes before': ('15 минут бұрын', 'За 15 минут'),
    '1 hour before': ('1 сағат бұрын', 'За 1 час'),
    '3 hours before': ('3 сағат бұрын', 'За 3 часа'),
    '1 day before': ('1 күн бұрын', 'За 1 день'),
    '2 days before': ('2 күн бұрын', 'За 2 дня'),
    'title': ('атауы', 'название'),
    'due': ('мерзімі', 'срок'),
    'reminder': ('еске салғыш', 'напоминание'),
    'deadline': ('дедлайн', 'дедлайн'),
    'deadlines': ('дедлайндар', 'дедлайны'),
    'The deadline is saved.': ('Дедлайн сақталды.', 'Дедлайн сохранён.'),
    'The deadline is updated.': ('Дедлайн жаңартылды.', 'Дедлайн обновлён.'),
    'The deadline is deleted. Its reminder will not be sent.': ('Дедлайн жойылды. Оның еске салғышы жіберілмейді.', 'Дедлайн удалён. Напоминание по нему не будет отправлено.'),
    'Email delivery': ('Email жіберу', 'Отправка email'),
    'New request for the IT duty service': ('IT кезекші қызметіне жаңа өтінім', 'Новая заявка для дежурной IT-службы'),
    'Request assigned to a specialist': ('Өтінім маманға тағайындалды', 'Заявка назначена специалисту'),
    'Deadline reminder': ('Дедлайн туралы еске салғыш', 'Напоминание о дедлайне'),
    'Pending': ('Кезекте', 'В очереди'),
    'Sending': ('Жіберілуде', 'Отправляется'),
    'Sent': ('Жіберілді', 'Отправлено'),
    'Failed': ('Жіберілмеді', 'Не отправлено'),
    'Cancelled': ('Болдырылмады', 'Отменено'),
    'outgoing email': ('шығыс хат', 'исходящее письмо'),
    'outgoing emails': ('шығыс хаттар', 'исходящие письма'),
    'delivery attempt': ('жіберу әрекеті', 'попытка отправки'),
    'delivery attempts': ('жіберу әрекеттері', 'попытки отправки'),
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
    "%(total)s unread": (
        ["%(total)s оқылмаған", "%(total)s оқылмаған"],
        ["%(total)s непрочитанное", "%(total)s непрочитанных", "%(total)s непрочитанных", "%(total)s непрочитанного"],
    ),
    "%(total)s request found": (
        ["%(total)s өтінім табылды", "%(total)s өтінім табылды"],
        ["Найдена %(total)s заявка", "Найдено %(total)s заявки", "Найдено %(total)s заявок", "Найдено %(total)s заявки"],
    ),
    "Too many failed attempts. Try again in %(minutes)s minute.": (
        ["Сәтсіз әрекеттер тым көп. %(minutes)s минуттан кейін қайталаңыз.", "Сәтсіз әрекеттер тым көп. %(minutes)s минуттан кейін қайталаңыз."],
        [
            "Слишком много неудачных попыток. Повторите через %(minutes)s минуту.",
            "Слишком много неудачных попыток. Повторите через %(minutes)s минуты.",
            "Слишком много неудачных попыток. Повторите через %(minutes)s минут.",
            "Слишком много неудачных попыток. Повторите через %(minutes)s минуты.",
        ],
    ),
    "%(total)s new request today": (
        ["Бүгін %(total)s жаңа өтінім", "Бүгін %(total)s жаңа өтінім"],
        ["Сегодня %(total)s новая заявка", "Сегодня %(total)s новые заявки", "Сегодня %(total)s новых заявок", "Сегодня %(total)s новой заявки"],
    ),
    "%(total)s to take into work": (
        ["Жұмысқа алу керек: %(total)s", "Жұмысқа алу керек: %(total)s"],
        ["Взять в работу: %(total)s", "Взять в работу: %(total)s", "Взять в работу: %(total)s", "Взять в работу: %(total)s"],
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
    return path, "\n\n".join(out) + "\n", missing


def main():
    results = {lang: fill(lang) for lang in ("kk", "ru", "en")}
    problems = {lang: missing for lang, (_, _, missing) in results.items() if missing}
    if not problems:
        # Файлдар тек бәрі аударылғанда жазылады: жартылай толтырылған каталог қалмайды.
        for path, text, _ in results.values():
            path.write_text(text, encoding="utf-8")
    if problems:
        for lang, items in problems.items():
            for msgid in items:
                print(f"[{lang}] no translation: {msgid}", file=sys.stderr)
        sys.exit(1)
    print("kk, ru, en: all messages translated")


if __name__ == "__main__":
    main()
