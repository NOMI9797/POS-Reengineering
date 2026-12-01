# Reengineered POS (Django)

## Setup

Requires **Python 3.12 or 3.13**. Django 5.2 LTS does not support newer Python versions yet.

```bash
cd reengineered
python3.12 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py test              # run all tests
python manage.py import_legacy ../legacy-pos/data-sample    # load the legacy data, once, on an empty database
python manage.py runserver
```

`import_legacy` prints a validation report (rows read, imported and rejected per file; data fixes; row counts; foreign-key check). Add `--strict` to import nothing if any row is rejected. See `docs/07-data-restructuring.md`.

## Configuration (environment variables)

| Variable | Default | Purpose |
|---|---|---|
| `DJANGO_SECRET_KEY` | dev-only key | Secret key (set in any shared or deployed environment) |
| `DJANGO_DEBUG` | `1` | `0` to turn debug off |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | Comma-separated host names |
| `POS_DB_ENGINE` | `django.db.backends.sqlite3` | e.g. `django.db.backends.postgresql` |
| `POS_DB_NAME`, `POS_DB_USER`, `POS_DB_PASSWORD`, `POS_DB_HOST`, `POS_DB_PORT` | SQLite file `db.sqlite3` | Database connection |

## Architecture (target)

```
Presentation   Django views + templates (MVT)          ← Member C
Business       <app>/services.py, domain models, core/ ← Members A, C
Data access    <app>/repositories.py over Django ORM   ← Member B
Database       SQLite (dev/test) / PostgreSQL           ← Member B
```

| App | Responsibility | Legacy origin |
|---|---|---|
| `core` | Shared value objects (`Money`) | `util/Util.java`, `double` money fields |
| `members` | Members and loyalty points | `customer/member/*` |
| `inventory` | Categories, products, stock | `category/*`, `product/*` |
| `vendors` | Vendors and the categories they supply | `vendor/*`, `Vendors<CAT>.dat` |
| `discounts` | Discount table | `discount/*` |
| `sales` | Sales and sale lines | `transaction/*` |
| `accounts` | Storekeeper access (Django `User`) | `storekeeper/*` |
| `legacy_import` | One-off migration of the legacy `.dat` files | every `load()` method, `Util.splitCsv` |

Data access rule: services call `<app>/repositories.py`; only repositories use `Model.objects` (refactoring B1). The base class is `core/repository.py`.

The application includes authenticated pages for checkout, categories, members, products, understock orders, discounts and reports. Create a Django superuser (`python manage.py createsuperuser`) to sign in; authentication uses Django's built-in user store. See `../docs/09-forward-engineering-member-C.md` for architecture and regression coverage.
