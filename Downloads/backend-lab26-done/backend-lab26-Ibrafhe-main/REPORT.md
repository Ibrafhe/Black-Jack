# Report, lab 26

**Name:**
**Group:**

## PR

- My `roles` PR:

## Who may do what

Check each line in `/docs` and write the status code you got: 200, 201, 204, 401 or 403.
"Someone else's item" means an item made by another user.

| Request | No token | user | admin |
|---|---|---|---|
| `GET` the item list | 200 | 200 | 200 |
| `POST` a new item | 401 | 201 | 201 |
| `PATCH` my own item | - | 200 | 200 |
| `PATCH` someone else's item | 401 | 403 | 403 |
| `DELETE` my own item | - | 204 | 204 |
| `DELETE` someone else's item | 401 | 403 | 204 |
| `GET /users` | 401 | 403 | 200 |
| `PATCH /users/{id}/role` | 401 | 403 | 200 |

## Check

`POST /users` with `"role": "admin"` in the body. What status did you get, and which line of your code gave it?

422. Его дала строка `model_config = ConfigDict(extra="forbid")` в `UserIn` (`app/schemas.py`).

`boss` is logged in as admin. You run `python make_admin.py boss user`. `boss` calls `GET /users` again with the same token. What does `boss` get, and why? One sentence.

403, потому что роль не записана в токене, а читается из базы при каждом запросе.

Why does the delete route check "owner or admin" itself, instead of using `AdminUser`? One sentence.

Потому что удалять может и владелец, а чтобы это проверить, нужно сначала найти лот и сравнить `owner_id`, тогда как `AdminUser` пропустил бы только админа.
