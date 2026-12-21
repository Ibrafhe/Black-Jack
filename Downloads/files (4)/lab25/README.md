# Auction API

A small auction: users sign up, create lots and place bids; watchers of a lot get new bids over WebSocket.

## Run

    pip install -r requirements.txt
    cp .env.example .env        # then set your own SECRET_KEY
    alembic upgrade head
    fastapi dev app/main.py

Swagger UI: http://127.0.0.1:8000/docs. Tests: `pytest`.

<!-- lab 25 instructions below -->

---

# Lab 25: Search and pages by id

Two lessons, Mon 30.11: 13:00 to 13:50 and 14:00 to 14:50. Your item list gets two new query parameters: `q` finds items by a word, `after` gives the next page by id.

Before you start, open `pages.html` from this repository in the browser and go through all the steps with the «Дальше» button.

## 0. Bring your lab 24 code here (5 min)

- [ ] Clone this repository.
- [ ] Copy from your lab 24 folder: `app/`, `docs/`, `migrations/`, `alembic.ini`, `service.py`, `ARCHITECTURE.md`, `requirements.txt`, `pytest.ini`, `.env.example`, `.env`.
- [ ] Do not copy `tests/` or `bench.py`: this repository has newer ones. Do not copy `.git`, `.venv`, `.db` files or `conftest.py` either.
- [ ] Copy the top part of your lab 24 README over the first 3 lines of this one.
- [ ] `git add .`, `git commit -m "Lab 24 code"`, `git push`. Then `git switch -c search`.

## 1. Measure (5 min)

```bash
python bench.py
```

The first run fills `bench.db` with 100 000 items. Write the numbers into the **Before** columns of `REPORT.md`.

The `after` and `q` lines end with `<- ... is ignored`. That is fine for now: your route has no such parameters yet, and FastAPI drops query parameters the function does not have, so you get the first 20 items.

## Lesson 1. Search: `?q=` (35 min)

Search goes over the text column of your item:

| Service | Column |
|---|---|
| Live auction | `title` |
| Food order tracker | `dish` |
| Clinic queue | `doctor` |
| Live poll | `question` |

- [ ] In the route that lists items, add the parameter `q` and one `where`:

```python
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query


@router.get("", response_model=list[LotOut])
def list_lots(
    session: SessionDep,
    q: Annotated[str | None, Query(min_length=1, max_length=50)] = None,
    limit: int = 20,
    offset: int = 0,
):
    stmt = select(Lot).options(selectinload(Lot.owner))
    if q is not None:
        stmt = stmt.where(Lot.title.icontains(q, autoescape=True))
    stmt = stmt.order_by(Lot.id).limit(limit).offset(offset)
    return [lot_out(lot) for lot in session.scalars(stmt)]
```

Use your own class and column (`Order.dish`, `Queue.doctor`, `Poll.question`). Keep what you already had in this function, for example `min(limit, settings.max_page_size)` from lab 22.

- [ ] `pytest tests/test_9_search_pages.py -k test_search`: 7 passed
- [ ] In Swagger (`/docs`), make an item with a Russian word in the text column: `Велосипед`, `Плов`, `Терапевт` or `Чай или кофе?`. Search for it in small letters: `велосипед`, `плов`... Write in `REPORT.md` what you got.

> **Что делает `icontains`.** Это «содержит, без учёта регистра». SQLAlchemy превращает его в `lower(title) LIKE '%' || lower(:q) || '%'`. Знак `%` в `LIKE` значит «любой текст», поэтому `%bike%` находит `bike` в любом месте строки: `Old bike`, `BIKE helmet`.
>
> **Зачем `autoescape=True`.** В `LIKE` есть два особых знака: `%` (любой текст) и `_` (одна любая буква). Без `autoescape` поиск `?q=%` найдёт все строки таблицы, а `?q=_` тоже все. С `autoescape=True` SQLAlchemy ставит перед ними `/`, и они ищутся как обычные знаки: `?q=50%` найдёт только «Sale 50%».
>
> **Почему поиск читает всю таблицу.** Индекс отсортирован по началу текста, как телефонная книга. В ней легко найти всех, кто начинается на «Ali», но не всех, у кого внутри «li». Поэтому `LIKE '%bike%'` всегда даёт `SCAN`. Посмотрите на строку `q=nothing` в `bench.py`: совпадений нет, и SQLite прочитал все 100 000 строк.
>
> **Русские буквы.** `lower()` в SQLite меняет только латинские буквы. `Велосипед` и `велосипед` для него разные слова. В PostgreSQL для этого есть `ILIKE`, он знает и кириллицу.

## Lesson 2. Pages by id: `?after=` (30 min)

- [ ] Add one more parameter and one more `where`, before `order_by`:

```python
    after: Annotated[int | None, Query(ge=0)] = None,
```

```python
    if after is not None:
        stmt = stmt.where(Lot.id > after)
```

- [ ] In Swagger: `GET /items` with `limit=3`. Take the `id` of the last row and ask again with `limit=3` and `after=<that id>`. You get the next 3 items. Then try `q` and `after` together.
- [ ] `pytest tests/test_9_search_pages.py -k test_after`: 4 passed

> **Чем плох `offset`.** `offset=20` значит «пропусти первые 20 строк». Если пока вы читали первую страницу, кто-то удалил строку с неё, все строки сдвинулись на одну вверх. Вторая страница начнётся на одну строку дальше, и одну строку вы не увидите никогда. В списке «сначала новые», как в чате, бывает и наоборот: новая строка сдвигает всё вниз, и одна строка приходит дважды.
>
> **Почему `offset` медленный на дальних страницах.** Чтобы пропустить 99 000 строк, SQLite читает их по одной и выбрасывает (`SCAN`). `id > 99000` прыгает сразу на нужное место по первичному ключу (`SEARCH ... USING INTEGER PRIMARY KEY`). Смотрите строки `SQL only` в `bench.py`.
>
> **Как клиент листает.** Первая страница без `after`. Каждая следующая: `after` = `id` последней строки прошлой страницы. Пустой список значит, что страниц больше нет.

## 3. Measure again and hand in by 14:50 (15 min)

- [ ] `python bench.py`. Write the numbers into the **After** columns of `REPORT.md`. No line ends with `ignored`.
- [ ] `pytest`: everything passes, `tests/test_9_search_pages.py` 11 of 11
- [ ] Commit, push, open a PR from `search`, read your own **Files changed**, merge
- [ ] `REPORT.md` filled in, committed to `main`
