# Project ERASE repository architecture

Project ERASE is a Django website. The [Django website guide](code/ERASEwebsite/ARCHITECTURE.md) shows where to find the routes, backend code, templates, and tests for each feature.

## Repository directories

| Directory | What lives there |
| --- | --- |
| [`code/`](code/) | Website source. The Django project and its apps are under [`code/ERASEwebsite/`](code/ERASEwebsite/). |
| [`docs/`](docs/) | Project documentation, including the Sprint 1 draft report. |
| [`Sprint1/`](Sprint1/), [`Sprint2/`](Sprint2/), [`Sprint3/`](Sprint3/), [`Sprint4/`](Sprint4/) | Sprint records. Each has a `Sprint_Report/` directory. Sprints 1 and 4 also have meeting minutes in `MoM/`. |
| [`.github/workflows/`](.github/workflows/) | GitHub Actions configuration. The [CI workflow](.github/workflows/ci.yml) runs Django checks and tests, then handles production migrations and deployment for `main`. |

## Entry points and configuration

| File | What it does |
| --- | --- |
| [`README.md`](README.md) | Local setup, production configuration, and contribution instructions. |
| [`code/ERASEwebsite/manage.py`](code/ERASEwebsite/manage.py) | Entry point for Django commands such as `runserver`, `migrate`, and `test`. |
| [`requirements.txt`](requirements.txt) | Python dependencies for the website. |
| [`vercel.json`](vercel.json) | Routes deployed requests to Django through `mysite/wsgi.py`. |
| [`neon.ts`](neon.ts) | Neon CLI configuration. Django reads its database connection settings in [`mysite/settings.py`](code/ERASEwebsite/mysite/settings.py). |
| [`check_db.py`](check_db.py), [`check_workshops.py`](check_workshops.py) | Diagnostic scripts that query workshop records. |

Django's apps share a database. The default is a local SQLite file. Production uses Neon PostgreSQL through `DATABASE_URL`. See [production and local setup](README.md#production-vs-local-environment) for deployment details.
