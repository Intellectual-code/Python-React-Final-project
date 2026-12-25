# Онлайн-аукцион — Python + React

Учебный проект: бэкенд на FastAPI + Strawberry GraphQL, фронтенд на React + Vite.

## Структура

```
backend/
├─ main.py            запуск FastAPI, CORS, подключение роутеров
├─ config.py          настройки из .env (DATABASE_URL, CORS_ORIGINS)
├─ models/__init__.py таблицы SQLAlchemy: User, Category, Lot, Bid
└─ routers/
   ├─ graphql.py      схема GraphQL: категории, лоты, вход, создание лота, ставка
   └─ sse.py          SSE-поток обновлений (/sse)

frontend/
├─ index.html
├─ vite.config.js     прокси /graphql → http://127.0.0.1:8000
├─ public/images/     фоновое изображение
└─ src/
   ├─ main.jsx        точка входа
   ├─ App.jsx         весь интерфейс: каталог, лот, «мои», форма лота
   ├─ api.js          запросы к GraphQL
   └─ styles.css      оформление
```

## Запуск бэкенда

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
.\.venv\Scripts\python -m uvicorn main:app --port 8000
```

При первом запуске создаётся `auction.db` и заполняются категории.

## Запуск фронтенда

```powershell
cd frontend
npm install
npm run dev
```

Открыть http://127.0.0.1:5173

## Как пользоваться

1. В шапке ввести имя и нажать «Войти».
2. «+ Создать лот» — выставить лот на продажу.
3. На странице лота сделать ставку (минимум — текущая цена + шаг).
4. «Мои лоты и ставки» — свои лоты и история ставок со статусом.

Данные обновляются автоматически каждые 5 секунд.
