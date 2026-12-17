# Auction API

A small auction: users sign up, create lots and place bids; watchers of a lot get new bids over WebSocket.

## Run

    pip install -r requirements.txt
    cp .env.example .env        # then set your own SECRET_KEY
    alembic upgrade head
    fastapi dev app/main.py

Swagger UI: http://127.0.0.1:8000/docs. Tests: `pytest`.

<!-- lab 24 instructions below -->

---

# Lab 24: Make it fast: N+1 and an index

One hour on your own, Thu 26.11, 15:00 to 15:50. You measure your API on a big database, fix two slow spots and measure again.

Before you start, open `n-plus-1.html` from this repository in the browser and go through all the steps with the «Дальше» button.

## 0. Bring your lab 23 code here (5 min)

- [ ] Clone this repository.
- [ ] Copy from your lab 23 folder: `app/`, `docs/`, `migrations/`, `alembic.ini`, `service.py`, `ARCHITECTURE.md`, `requirements.txt`, `pytest.ini`, `.env.example`, `.env`.
- [ ] Do not copy `tests/`: this repository has all the tests already, from lab 20 to today. Do not copy `.git`, `.venv`, `.db` files or `conftest.py` either.
- [ ] Copy the top part of your lab 23 README over the first 3 lines of this one.
- [ ] `git add .`, `git commit -m "Lab 23 code"`, `git push`. Then `git switch -c speed`.

## 1. Measure (5 min)

```bash
python bench.py
```

The first run fills `bench.db` with 500 users, 2 000 items and 200 000 actions. It takes a few seconds. Write all the numbers and the SQLite plan into the **Before** columns of `REPORT.md`.

> **Что делает `bench.py`.** Он создаёт отдельную базу `bench.db` (ваша база и `test.db` не трогаются), заполняет её через ваши же миграции и делает запросы к вашему API. Для каждого запроса он считает, сколько SQL-запросов ушло в базу и сколько миллисекунд это заняло. `/items` и `/actions` в таблице это ваши слова, например `/lots` и `/bids`.

## 2. Fix N+1 (20 min)

Look at the **SQL queries** column. To show 1 000 actions, your API asks the database hundreds of times: once for the list, then once more for the author of almost every row.

- [ ] In the route that lists items, add `.options(selectinload(...))` with the relationship to the owner:

```python
from sqlalchemy.orm import selectinload

stmt = select(Lot).options(selectinload(Lot.owner)).order_by(Lot.id).limit(limit).offset(offset)
```

- [ ] In the route that lists the actions of one item, do the same with the relationship to the author:

```python
stmt = select(Bid).options(selectinload(Bid.author)).where(Bid.lot_id == lot_id).order_by(Bid.id)
```

Use your own class and relationship names (`Order.owner`, `Ticket.author`, `Vote.user`...). They are in `app/models.py`.

- [ ] `python bench.py` again. Write the numbers into **After selectinload**.

> **Что такое N+1.** Код берёт список из N строк одним запросом. Потом для каждой строки пишет `lot.owner.name`, и SQLAlchemy тихо делает ещё один запрос за владельцем. Итого 1 + N запросов. На 5 строках этого не видно, на 1 000 строк это сотни лишних походов в базу.
>
> **Что делает `selectinload`.** Говорит SQLAlchemy заранее: «владельцы тоже понадобятся». Тогда после списка идёт ровно один запрос `SELECT ... FROM users WHERE id IN (3, 7, 9, ...)` сразу за всеми владельцами. Было 1 + N запросов, стало 2.
>
> **Владелец берётся через `session.get(User, ...)`.** Тогда `selectinload` не поможет: он работает только со связью (`relationship`). Замените на `lot.owner.name`, связь у вас уже есть в `app/models.py`.

## 3. Add an index (15 min)

Look at the SQLite plan line: `SCAN bids`. To find the actions of one item, SQLite reads all 200 000 rows.

- [ ] In `app/models.py`, on the actions column that points to the item, add `index=True`:

```python
lot_id: Mapped[int] = mapped_column(ForeignKey("lots.id"), index=True)
```

- [ ] Make and apply a migration, as in lab 23:

```bash
alembic revision --autogenerate -m "index on the item column"
alembic upgrade head
```

- [ ] Open the new migration: it has `create_index`. `python bench.py` again (it applies the migration to `bench.db` itself). The plan now says `SEARCH ... USING INDEX`. Write the numbers into **After index**.

> **Что такое индекс.** Как алфавитный указатель в конце учебника: чтобы найти тему, вы не листаете всю книгу, а смотрите номер страницы. Индекс по `lot_id` это отсортированный список «номер лота: где лежат его строки». SQLite прыгает сразу к нужным строкам и не читает остальные.
>
> **Почему не на каждый столбец.** Индекс занимает место, и при каждой вставке или изменении строки его тоже надо обновить. Поэтому индекс ставят на столбцы, по которым часто ищут (`WHERE`), и прежде всего на внешние ключи. SQLite сам их не индексирует.

## 4. Hand in by 15:50

- [ ] `pytest`: everything passes, `tests/test_8_speed.py` 3 of 3
- [ ] Commit, push, open a PR from `speed`, read your own **Files changed**, merge
- [ ] `REPORT.md` filled in, committed to `main`
