# Todo API

Build a REST API for managing a todo list.

## Tech Stack

- Python 3 with Flask
- SQLite for storage
- No frontend — API only

Runnable with:
```bash
pip install flask
python app.py
```

Server starts on `http://localhost:5000`.

## API Endpoints

**POST /todos** — Create a todo
```json
{"title": "Buy groceries", "due_date": "2025-04-01"}
```
`title` is required. `due_date` is optional (ISO 8601 format). Returns the created todo with `id`, `title`, `due_date`, `done` (false), `created_at`.

**GET /todos** — List all todos
- `?done=true` — filter by completion status
- `?search=groceries` — search titles
- `?sort=due_date` — sort by: `created_at` (default), `due_date`, `title`
- Returns array of todo objects

**GET /todos/{id}** — Get a single todo. 404 if not found.

**PATCH /todos/{id}** — Update a todo. Can update `title`, `due_date`, or `done`.

**DELETE /todos/{id}** — Delete a todo. 404 if not found.

**POST /todos/{id}/done** — Mark as done. Sets `done=true` and `completed_at` to now.

**DELETE /todos/{id}/done** — Mark as not done. Sets `done=false` and clears `completed_at`.

**GET /stats** — Return counts:
```json
{"total": 12, "done": 5, "pending": 7, "overdue": 2}
```
`overdue` = not done and `due_date` is in the past.

## Database Schema

```sql
CREATE TABLE todos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    due_date TEXT,
    done BOOLEAN NOT NULL DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP
);
```

Database created automatically on first run.

## Requirements

- Proper HTTP status codes: 201 for create, 404 for not found, 400 for bad input
- Reject empty titles
- JSON responses for everything, including errors
- CORS headers enabled
- Empty database should not crash any endpoint

## File Structure

```
app.py     # Everything in one file
```

One file. That's it.
