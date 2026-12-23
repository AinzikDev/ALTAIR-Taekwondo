# SPORT CLUB ALTAIR

Профессиональный сайт клуба GTF Taekwon-Do на Django REST Framework и React. Профили, статистика, расписание, цены и медиа загружаются из API. Сайт не использует случайные фото или неподтверждённые эмблемы; публичные фото несовершеннолетних требуют подтверждённого согласия.

## Требования

- Python 3.12+
- Node.js 20+
- PostgreSQL 14+ для production (локально используется SQLite)

## Локальный запуск Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Сгенерируйте уникальный `DJANGO_SECRET_KEY` для локального `.env`:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(64))"
```

Вставьте результат в `.env`, затем выполните:

```powershell
python manage.py migrate
python manage.py bootstrap_club
$env:INITIAL_COACH_PASSWORD = '<temporary password>'
python manage.py setup_initial_coach
Remove-Item Env:INITIAL_COACH_PASSWORD
python manage.py createsuperuser
python manage.py runserver
```

API: `http://127.0.0.1:8000/api/v1/`; Django Admin: `http://127.0.0.1:8000/admin/`.

Локальный режим использует SQLite и `backend/media/`. Production требует PostgreSQL и Cloudinary. Не коммитьте `.env`. Настройки ниже задаются в Environment Variables Render, а не в исходном коде:

```dotenv
DATABASE_URL=<Render PostgreSQL connection string>
DJANGO_SECRET_KEY=<уникальный-секрет>
DJANGO_DEBUG=false
DJANGO_ALLOWED_HOSTS=altair-api.onrender.com
CORS_ALLOWED_ORIGINS=https://your-project.vercel.app
CLOUDINARY_URL=cloudinary://<api-key>:<api-secret>@<cloud-name>
CLOUDINARY_STORAGE_ENABLED=true
```

`CLOUDINARY_URL` — секрет, хранится только на Backend. Production процесс прекращает запуск без Django secret key, PostgreSQL и Cloudinary. Cloudinary хранит загруженные файлы, PostgreSQL — ссылки, идентификаторы и метаданные.

`bootstrap_club` создаёт известные сведения и предварительные значения из референса для Санжара Жакшылыкова: 3 дан, 10 лет стажа, 1999 год рождения. Их можно редактировать в Django Admin. Команда не перезаписывает непустые значения. Биография, контакты, расписание, цены и фото не выдумываются.

### Настройка данных и ролей

1. Войдите в `/admin/`.
2. Назначьте сотруднику роль `coach` или `admin` и включите `Staff status`, если ему нужен Django Admin. Роль назначается только через Django Admin. Регистрация сайта создаёт заявку и учётную запись заявителя; роль спортсмена выдаётся после одобрения.
3. Создайте профили тренеров, привяжите учётные записи и добавьте подтверждённые фотографии. Укажите клубные контакты и расписание.
4. Создайте профили спортсменов, назначьте тренера и группу. Публичность профиля, возрастная категория и согласие законного представителя доступны только сотрудникам.
5. Добавляйте соревнования, результаты, достижения, расписание и цены через Admin.
6. Тренер управляет публикациями на `/coach/dashboard/`; `/archive` доступен посетителям для просмотра опубликованных материалов. Старый адрес `/media` продолжает работать. Публикация материалов несовершеннолетнего или спортсмена с неизвестным возрастом требует согласия законного представителя.

### Регистрация и панель тренера

- Форма регистрации находится на `/register`; пользователь указывает имя, фамилию, телефон и пароль. После отправки заявка появляется со статусом `PENDING`.
- При первоначальной настройке задайте `INITIAL_COACH_PASSWORD` только в окружении backend и выполните `python manage.py setup_initial_coach`. Команда создаёт логин `coach` с ролью `coach`, не создаёт дубликат и не перезаписывает пароль существующей учётной записи. При первом входе тренер обязан сменить временный пароль. Панель и API доступны только этому аккаунту и администраторам.
- Тренер входит с логином `coach` и временным паролем, заданным для команды; после смены пароля открывается `/coach/dashboard/`.
- Назначайте роль тренера через Django Admin (`/admin/` → Users → Role). Обычная регистрация не позволяет назначить роль или изменить статус.
- Чтобы включить уведомления WhatsApp, настройте на backend переменные `WHATSAPP_ACCESS_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_TRAINER_TO`, `WHATSAPP_GRAPH_API_VERSION`, `WHATSAPP_TEMPLATE_NAME`, `WHATSAPP_TEMPLATE_LANGUAGE` и `PUBLIC_SITE_URL`. Создайте и дождитесь одобрения шаблона в Meta WhatsApp Manager. Его язык и имя должны совпадать с переменными окружения; тело шаблона должно содержать три переменные в таком порядке: имя и фамилия заявителя, дата регистрации, ссылка на `/coach/dashboard/`. Без настроенного шаблона уведомления отключены, регистрация работает.

## Локальный запуск Frontend

```powershell
cd frontend
npm ci
Copy-Item .env.example .env
npm.cmd run dev
```

Скопируйте `.env.example` в `.env`, откройте `http://localhost:5173`. `VITE_API_URL` задаёт API Backend. В PowerShell используйте `npm.cmd`, если системная политика блокирует `npm.ps1`. Production-сборка: `npm.cmd run build`, результат — `frontend/dist/`.

## Развёртывание: GitHub, Vercel, Render и Cloudinary

1. Создайте GitHub-репозиторий и отправьте проект в ветку `main`. Проверьте, что `.env`, база данных и локальные медиа не попадают в коммит.
2. Импортируйте репозиторий в Vercel, Root Directory укажите `frontend`. Задайте Environment Variable `VITE_API_URL=https://altair-api.onrender.com/api/v1`. `frontend/vercel.json` настраивает SPA-маршрутизацию, fallback для React Router и заголовки безопасности.
3. Создайте Cloudinary account. `CLOUDINARY_URL` добавьте только в Render → Environment; не сохраняйте его в GitHub или Vercel.
4. В Render выберите **New → Blueprint**, подключите репозиторий и примените `render.yaml`. Blueprint создаёт PostgreSQL и Web Service; первый запуск выполняет миграции, идемпотентную загрузку начальных сведений, `collectstatic` и запуск Gunicorn.
5. После назначения домена Vercel замените `CORS_ALLOWED_ORIGINS` в Render на точный `https://...` origin сайта и redeploy Backend. `DJANGO_ALLOWED_HOSTS` должен содержать домен Render Backend.
6. Включите Production Deployments из `main` в Vercel и Auto Deploy в Render. Frontend и Backend обновляются независимо; PostgreSQL и Cloudinary живут отдельно от сборок и сохраняются между деплоями.
7. Настройте резервное копирование Render PostgreSQL и проверьте восстановление дампа. Глубина резервных копий зависит от тарифа; сам деплой не является резервной копией.

Vercel встраивает `VITE_*` переменные в браузерную сборку — там допустим только публичный API URL. Никакие Cloudinary API-ключи или секреты не помещайте во Frontend.

### Облачные медиа и массовая загрузка

В production все загружаемые через API и Django Admin файлы хранятся как закрытые authenticated assets в Cloudinary, а не на диске Render или в GitHub. Backend подписывает запросы к закрытым файлам и отдаёт их только после проверки владельца, роли, статуса модерации и согласия. Для галереи Cloudinary формирует оптимизированные миниатюры, Frontend использует lazy loading.

Форма «Массовая загрузка» принимает сразу несколько фото/видео, показывает локальный предпросмотр, позволяет выбрать спортсмена, категорию и подпись, а также отображает прогресс каждого файла. Каждый файл до 50 МБ отправляется отдельной записью (не более двух параллельно) и независимо проходит проверку и модерацию.

## API и безопасность

- JWT: `POST /api/v1/auth/token/`, `POST /api/v1/auth/token/refresh/`, отзыв refresh-токена: `POST /api/v1/auth/token/blacklist/`, регистрация: `POST /api/v1/auth/register/`, текущий пользователь: `/api/v1/auth/me/`. Access/refresh токены имеют короткий срок жизни, refresh токены ротируются и ограничиваются по частоте.
- Публичные данные доступны через `/coaches/`, `/athletes/`, `/competitions/`, `/achievements/`, `/media/`, `/schedule/`, `/pricing/`, `/club/` и `/stats/`. Защищённые медиа обслуживаются через `/api/v1/assets/...`; каталог загрузок не публикуется напрямую.
- Списки используют пагинацию, поиск и профильные фильтры. Сервер применяет роль и права владельца на каждом защищённом API запросе. Помощники ограничены назначенными группами.
- Загрузки ограничены 50 МБ, проверяются по расширению и сигнатуре содержимого; медиа по умолчанию ожидает модерации. API ограничивает частоту запросов, особенно регистрацию, вход и форму контактов.
- Для несовершеннолетних не публикуются точные даты рождения и личные контакты. Неодобренные файлы доступны только автору и уполномоченным сотрудникам; публичные файлы детей требуют согласия законного представителя.
- Production использует HTTPS redirect, secure cookies, HSTS, отдельные allowed hosts/CORS, приватное Cloudinary storage и логи административных изменений.

До публичного запуска настройте реальные домены и Cloudinary, резервное копирование/восстановление PostgreSQL, мониторинг, антивирусную проверку медиа и политику хранения/удаления пользовательских данных. Реальный deploy требует принадлежащих владельцу учётных записей Render, Vercel и Cloudinary; конфигурация проекта подготовлена, но без этих учётных данных сервисы не опубликованы.
