# DevTrackr API

DevTrackr is a local task-management API for solo developers. Create and organize tasks, search them with PostgreSQL full-text search, track time, and review your activity and productivity metrics. The project uses FastAPI, SQLAlchemy, PostgreSQL, and Alembic. Swagger UI gives you a way to try the API from your browser.

## Quick start

Install Git, [uv](https://docs.astral.sh/uv/getting-started/installation/), Python 3.11 or newer, and Docker with Compose. On Windows, start Docker Desktop in Linux container mode and wait for `docker version` to show a **Server** section.

From the repository root, run these commands in PowerShell, Bash, or Zsh:

```sh
uv sync --locked --all-extras
docker compose up -d --wait db
```

Add this line to a `.env` file in the repository root. These are the local credentials from [Docker Compose](docker-compose.yml).

```dotenv
DATABASE_URL=postgresql+psycopg2://dev:dev@127.0.0.1:5432/devtrackr
```

Apply migrations and start the API:

```sh
uv run --no-sync alembic upgrade head
uv run --no-sync uvicorn src.main:app --env-file .env --host 127.0.0.1 --port 8000
```

Open [Swagger UI](http://127.0.0.1:8000/docs). [`/ready`](http://127.0.0.1:8000/ready) should return HTTP 200 once the API can reach PostgreSQL.

If Compose cannot find the Docker Desktop Linux engine pipe, check that Docker Desktop is running and retry `docker version`. Use `docker compose ps db` to check PostgreSQL's health. In PowerShell, use `curl.exe -i http://127.0.0.1:8000/ready` to see the HTTP status.

## Five-minute Swagger demo

For each endpoint, expand it, click **Try it out**, fill in the fields, and click **Execute**.

1. **Register.** Send `{"email":"demo@example.com","username":"demo","password":"LocalDemo123!"}` to `POST /auth/register`. Use a fresh email and username if that account already exists, or sign in to the existing account.
2. **Sign in.** Send the same email and password to `POST /auth/login`. Copy the `access_token`, click **Authorize**, and paste only the token. Swagger adds the `Bearer` prefix. Call `GET /auth/me` to confirm the account.
3. **Create a task.** Send `{"title":"Try DevTrackr","estimated_minutes":15}` to `POST /tasks`. Save the returned task ID.
4. **Track time.** Send `{"task_id":1}` to `POST /time/start`, using your task ID in place of `1`. Check `GET /time/active`. Stop the timer with `POST /time/stop/{time_entry_id}`, using the ID returned by the start request. Use `{}` if Swagger shows a request body.
5. **Review the result.** Call `GET /time/entries` to see the saved time entry and `GET /activity` to find the task creation event. Try `GET /tasks/search` with `q=devtrackr` to find the task.

Swagger also lists endpoints for filtering, archiving, restoring tasks, and viewing metrics.

## Backend structure

| Path | Responsibility |
| --- | --- |
| [`src/main.py`](src/main.py) | Assemble the FastAPI app, register routers and middleware, and expose service probes. |
| [`src/routes/`](src/routes/) | Handle HTTP requests and responses and apply authentication and ownership dependencies. |
| [`src/schemas/`](src/schemas/) | Define and validate request and response data with Pydantic. |
| [`src/models/`](src/models/) | Map database tables and constraints with SQLAlchemy. |
| [`src/services/`](src/services/) | Coordinate application operations, including task writes and their activity entries. |
| [`src/core/`](src/core/) | Hold configuration, database sessions, authentication, and shared dependencies. |
| [`alembic/`](alembic/) and [`tests/`](tests/) | Version database changes and verify behavior through the API. |

Keeping HTTP handling, data validation, and transaction logic separate makes a change easier to trace and test. For example, the task route accepts the request and checks the user, while the task service coordinates what gets saved.

## What we learned

- **Use a transaction when two writes must agree.** Task creation, updates, and unarchive save the task change and its activity entry together. A regression test forces the activity insert to fail and checks that the task change rolls back. This prevents a failed response from leaving a task change behind.
- **Let the database enforce rules that must hold under concurrency.** Two timer requests can both pass an application-level check before either saves. A PostgreSQL partial unique index enforces one active timer per user. The integration test starts two requests together and verifies that only one succeeds.
- **Scope both records and counts to the signed-in user.** The activity feed and its optional total each have an isolation test. A count can reveal another user's activity even when their records are hidden.
- **Separate readiness from liveness.** `/live` shows whether the API process can respond. `/ready` checks database connectivity and returns HTTP 503 if PostgreSQL is unreachable. A load balancer can use readiness to decide when to send traffic. In local development, Compose runs PostgreSQL and Uvicorn runs separately, so you can observe both probes while stopping and restarting `db`. The Docker volume keeps your data between container restarts.
- **Test database-specific behavior on the real database.** GitHub Actions runs fast SQLite tests alongside a fresh PostgreSQL migration and smoke suite for search, transactions, and concurrent timer starts. Migration validation uses locked dependencies and runs on migration-related pull requests.

## Development checks

Run Ruff with the development dependencies installed:

```sh
uv run --no-sync ruff check .
uv run --no-sync ruff format --check .
```

For the SQLite test suite, set both database URLs before running pytest. In PowerShell:

```powershell
$env:DATABASE_URL = "sqlite:///:memory:"
$env:TEST_DATABASE_URL = "sqlite:///:memory:"
uv run --no-sync pytest
```

In Bash or Zsh:

```bash
DATABASE_URL=sqlite:///:memory: TEST_DATABASE_URL=sqlite:///:memory: uv run --no-sync pytest
```

The PostgreSQL smoke suite uses a separate, empty database. Create one in the `db` container, set `DATABASE_URL` to point to it, and run `uv run --no-sync alembic upgrade head`. With `RUN_POSTGRES_SMOKE_TEST=1` set, run `uv run --no-sync pytest tests/test_postgres_migrations.py --no-cov`. Drop that database after the run.

## License

MIT
