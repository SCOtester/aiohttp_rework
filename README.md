# Advertisements REST API

REST API на aiohttp для сайта объявлений.

## Возможности

- регистрация пользователя;
- вход пользователя;
- JWT-аутентификация;
- создание объявления;
- получение одного объявления;
- получение списка объявлений;
- редактирование объявления;
- удаление объявления.

## Стек

- aiohttp
- SQLAlchemy
- PostgreSQL
- asyncpg
- bcrypt
- PyJWT
- python-dotenv

## Структура проекта

- .env
- db.py
- server.py
- client.py
- requirements.txt

## Модели

### User

- id
- username
- email
- password_hash

### Advertisement

- id
- title
- description
- created_at
- owner_id

## Создать базу данных PostgreSQL:

CREATE DATABASE advertisements_db

## Запуск

python server.py

Сервер стартует на: http://127.0.0.1:8081


## Эндпоинты

### Регистрация

POST /users

Пример тела запроса (json):
{
  "username": "ivan",
  "email": "ivan@example.com",
  "password": "qwerty123"
}

### Вход

POST /login

Пример тела запроса:

{
  "email": "ivan@example.com",
  "password": "qwerty123"
}

Пример ответа:

{
  "token": "jwt_token",
  "user": {
    "id": 1,
    "username": "ivan",
    "email": "ivan@example.com"
  }
}

### Создание объявления

POST /advertisements

Требует заголовок: Authorization: Bearer <token>

Тело запроса:

{
  "title": "Продам велосипед",
  "description": "Почти новый"
}

### Получение списка объявлений

GET /advertisements

### Получение объявления по id

GET /advertisements/{advertisement_id}

### Редактирование объявления

PATCH /advertisements/{advertisement_id}

Требует Authorization: Bearer <token>

Тело запроса:

{
  "title": "Новое название",
  "description": "Новое описание"
}

### Удаление объявления

DELETE /advertisements/{advertisement_id}

Требует Authorization: Bearer <token>

## Статусы ответов

- 201 — успешно создано;
- 200 — успешно получено или изменено;
- 204 — успешно удалено;
- 400 — ошибка в данных запроса;
- 401 — ошибка аутентификации;
- 403 — попытка изменить чужое объявление;
- 404 — объект не найден;
- 409 — конфликт уникальности пользователя.

## Примеры curl

### Регистрация

curl -X POST http://127.0.0.1:8081/users \
  -H "Content-Type: application/json" \
  -d '{"username":"ivan","email":"ivan@example.com","password":"qwerty123"}'

### Вход

curl -X POST http://127.0.0.1:8081/login \
  -H "Content-Type: application/json" \
  -d '{"email":"ivan@example.com","password":"qwerty123"}'

### Создание объявления

curl -X POST http://127.0.0.1:8081/advertisements \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <token>" \
  -d '{"title":"Продам велосипед","description":"Почти новый"}'

### Получение объявления

curl http://127.0.0.1:8081/advertisements/1


### Редактирование объявления

curl -X PATCH http://127.0.0.1:8081/advertisements/1 \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <token>" \
  -d '{"title":"Продам велосипед недорого"}'

### Удаление объявления

curl -X DELETE http://127.0.0.1:8081/advertisements/1 \
  -H "Authorization: Bearer <token>"

## Работа из Jupyter Notebook

import subprocess
import sys
import time

server = subprocess.Popen([sys.executable, "server.py"])
time.sleep(2)

Проверка клиента:

!python client.py

Остановка сервера:

server.terminate()

