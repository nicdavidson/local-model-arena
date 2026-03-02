# MakerQueue — Local AI Coding Hackathon Challenge

## Overview

Build **MakerQueue**, a full-stack web application for managing a 3D print queue. Users bookmark projects from MakerWorld (makerworld.com), organize them with tags, queue them for printing, and track print history.

This is a single-user application for a home 3D printer farm. No auth required.

---

## Tech Stack (Required)

- **Backend:** Python 3.12+ with FastAPI
- **Database:** SQLite (single file, no external DB)
- **Frontend:** Single HTML file with embedded CSS and JavaScript (no build tools, no npm, no React)
- **Styling:** Dark theme, clean modern UI. No CSS frameworks (no Tailwind, no Bootstrap)
- **Server:** Uvicorn

The entire application must be runnable with:
```bash
pip install fastapi uvicorn aiofiles
python app.py
```

Then open `http://localhost:8000` in a browser.

---

## Data Model

### Projects Table
| Column | Type | Notes |
|--------|------|-------|
| id | INTEGER PRIMARY KEY | Auto-increment |
| url | TEXT NOT NULL | MakerWorld URL (e.g., `https://makerworld.com/en/models/123456`) |
| title | TEXT NOT NULL | Project name |
| author | TEXT | Designer/creator name |
| thumbnail_url | TEXT | URL to preview image (nullable) |
| description | TEXT | Short description or notes |
| tags | TEXT | Comma-separated tags (e.g., "home improvement,organizer,kitchen") |
| status | TEXT NOT NULL DEFAULT 'queued' | One of: `queued`, `printing`, `completed`, `failed`, `archived` |
| priority | INTEGER NOT NULL DEFAULT 0 | Higher number = higher priority. Used for sort order in queue |
| copies | INTEGER NOT NULL DEFAULT 1 | Number of copies to print |
| filament_type | TEXT | PLA, PETG, ABS, TPU, etc. |
| filament_color | TEXT | Color name or hex code |
| estimated_time_mins | INTEGER | Estimated print time in minutes (nullable) |
| notes | TEXT | User notes (print settings, modifications, etc.) |
| created_at | TIMESTAMP | When the project was bookmarked |
| queued_at | TIMESTAMP | When it was added to the print queue (nullable) |
| started_at | TIMESTAMP | When printing started (nullable) |
| completed_at | TIMESTAMP | When printing finished (nullable) |

### Tags Table
| Column | Type | Notes |
|--------|------|-------|
| id | INTEGER PRIMARY KEY | Auto-increment |
| name | TEXT NOT NULL UNIQUE | Tag name, lowercase |
| color | TEXT | Hex color for display (e.g., "#3b82f6") |

### Print History Table
| Column | Type | Notes |
|--------|------|-------|
| id | INTEGER PRIMARY KEY | Auto-increment |
| project_id | INTEGER | FK to projects |
| status | TEXT NOT NULL | `completed` or `failed` |
| started_at | TIMESTAMP | |
| completed_at | TIMESTAMP | |
| filament_used_g | REAL | Grams of filament used (nullable) |
| notes | TEXT | Post-print notes (quality issues, settings tweaks, etc.) |

---

## API Endpoints

### Projects

**POST /api/projects**
Create a new project from a MakerWorld URL. Request body:
```json
{
  "url": "https://makerworld.com/en/models/123456",
  "title": "Cable Management Clip",
  "author": "DesignerName",
  "thumbnail_url": "https://...",
  "description": "Under-desk cable clip, 2-slot",
  "tags": ["home improvement", "organizer"],
  "filament_type": "PLA",
  "filament_color": "black",
  "copies": 4,
  "notes": "Print at 0.2mm layer height"
}
```
Only `url` and `title` are required. Everything else is optional.

**GET /api/projects**
List projects with optional filters:
- `?status=queued` — filter by status
- `?tag=home+improvement` — filter by tag
- `?search=cable` — search title and description
- `?sort=priority` — sort by: `priority` (default), `created_at`, `title`
- `?order=desc` — sort order: `asc` or `desc` (default: desc for priority, desc for created_at, asc for title)

Returns array of project objects with tags as an array of strings.

**GET /api/projects/{id}**
Get a single project with full details including print history.

**PATCH /api/projects/{id}**
Update project fields. Any field from the create endpoint can be updated, plus:
```json
{
  "status": "printing",
  "priority": 5
}
```

**DELETE /api/projects/{id}**
Delete a project and its print history.

### Queue Operations

**POST /api/projects/{id}/start**
Mark a project as `printing`. Sets `started_at` to now.

**POST /api/projects/{id}/complete**
Mark a project as `completed`. Sets `completed_at` to now. Creates a print history record. Request body (optional):
```json
{
  "filament_used_g": 23.5,
  "notes": "Great quality, no issues"
}
```

**POST /api/projects/{id}/fail**
Mark a project as `failed`. Creates a print history record. Request body (optional):
```json
{
  "notes": "Spaghetti at layer 45, bed adhesion issue"
}
```

**POST /api/projects/{id}/requeue**
Reset a `completed`, `failed`, or `archived` project back to `queued`.

### Tags

**GET /api/tags**
List all tags with project counts.

**POST /api/tags**
Create a new tag:
```json
{
  "name": "tactical",
  "color": "#ef4444"
}
```

**PATCH /api/tags/{id}**
Update tag name or color.

**DELETE /api/tags/{id}**
Delete a tag (removes from all projects, does not delete projects).

### Stats

**GET /api/stats**
Return summary statistics:
```json
{
  "total_projects": 47,
  "queued": 12,
  "printing": 1,
  "completed": 30,
  "failed": 4,
  "total_print_time_mins": 4320,
  "total_filament_g": 1250.5,
  "tags": [
    {"name": "home improvement", "count": 15},
    {"name": "props", "count": 8}
  ]
}
```

---

## Frontend

The frontend is a single HTML file served by FastAPI at the root URL (`/`). It must be a complete, functional application — not a placeholder.

### Layout

Three-panel layout:
1. **Left sidebar** — Tag filter list, stats summary
2. **Main content** — Project cards in a grid or list view
3. **Right panel or modal** — Project detail/edit view

### Required Views

**Queue View (default)**
- Shows projects with status `queued`, sorted by priority (highest first)
- Each project card shows: thumbnail (or placeholder), title, tags as colored badges, priority indicator, filament type, estimated time, copy count
- Drag-to-reorder OR up/down priority buttons
- Quick action buttons: Start Print, Edit, Archive

**History View**
- Shows `completed` and `failed` projects
- Sortable by completion date
- Filter by status (completed/failed)
- Shows filament usage and print time stats

**All Projects View**
- Shows everything regardless of status
- Full search and filter capability

### Required Interactions

**Add Project**
- Modal or slide-out form
- Paste a MakerWorld URL into a field
- Manually fill in title, tags, filament info, notes
- Tag selector: existing tags as clickable chips, plus ability to create new tags inline

**Edit Project**
- Same form as add, pre-populated
- Ability to change any field including status

**Tag Management**
- Click a tag in the sidebar to filter
- Active tag filter shown as a pill that can be dismissed
- Tag colors used consistently throughout the UI

**Search**
- Search bar at the top of the main content area
- Filters title and description in real-time (debounced)
- Combines with tag filter (AND logic)

### UI Requirements

- Dark theme (dark background, light text, accent colors for tags and status)
- Responsive — works on both a desktop browser and a tablet
- Status indicators: color-coded badges for queued/printing/completed/failed/archived
- Thumbnails: show MakerWorld thumbnail if URL provided, otherwise show a styled placeholder with the first letter of the title
- Smooth transitions: fade or slide for modals, view changes
- Loading states: subtle spinners or skeleton loaders when fetching data
- Empty states: helpful messages when no projects match filters ("No projects in queue. Add one!")
- Confirmation dialog before deleting a project

---

## Quality Requirements

- All API endpoints return proper HTTP status codes (201 for create, 404 for not found, 422 for validation errors)
- Input validation: reject empty titles, invalid URLs (must contain makerworld.com), invalid status values
- Database is created automatically on first run if it doesn't exist
- No crashes on empty database — all views handle zero-data state gracefully
- SQL injection safe — use parameterized queries
- CORS enabled for local development

---

## File Structure

```
makerqueue/
  app.py          # FastAPI application, all routes, database setup
  index.html      # Complete frontend (HTML + CSS + JS)
  README.md       # Setup instructions and API documentation
```

Three files total. The application should be self-contained and runnable immediately after `pip install fastapi uvicorn aiofiles`.

---

## Example Seed Data

When the database is first created, insert these example projects so the UI isn't empty on first load:

```python
SEED_DATA = [
    {
        "url": "https://makerworld.com/en/models/187963",
        "title": "Under-Desk Cable Management Clip",
        "author": "Moducio",
        "tags": ["home improvement", "organizer"],
        "filament_type": "PLA",
        "filament_color": "black",
        "copies": 6,
        "priority": 3,
        "notes": "Print at 0.2mm, 3 walls, 15% infill",
        "estimated_time_mins": 12
    },
    {
        "url": "https://makerworld.com/en/models/462697",
        "title": "Gridfinity Baseplate 4x4",
        "author": "Pred",
        "tags": ["home improvement", "organizer", "gridfinity"],
        "filament_type": "PLA",
        "filament_color": "gray",
        "copies": 2,
        "priority": 5,
        "notes": "Need 8 total baseplates for the workbench",
        "estimated_time_mins": 180
    },
    {
        "url": "https://makerworld.com/en/models/155108",
        "title": "Mandalorian Helmet",
        "author": "3DPrintBunny",
        "tags": ["props", "cosplay"],
        "filament_type": "PETG",
        "filament_color": "silver",
        "copies": 1,
        "priority": 1,
        "notes": "Multi-part print, see instructions. Sand and paint after.",
        "estimated_time_mins": 720
    },
    {
        "url": "https://makerworld.com/en/models/32567",
        "title": "Picatinny Rail Phone Mount",
        "author": "TacticalPrints",
        "tags": ["tactical", "phone mount"],
        "filament_type": "PETG",
        "filament_color": "black",
        "copies": 2,
        "priority": 4,
        "notes": "PETG for heat resistance. Test fit before printing second copy.",
        "estimated_time_mins": 45
    },
    {
        "url": "https://makerworld.com/en/models/98234",
        "title": "Bathroom Shelf Corner Bracket",
        "author": "HomeFixIt",
        "tags": ["home improvement", "bathroom"],
        "filament_type": "PETG",
        "filament_color": "white",
        "copies": 4,
        "priority": 2,
        "status": "completed",
        "notes": "Worked great. PETG holds up well in humidity.",
        "estimated_time_mins": 35
    }
]
```

Also create these default tags with colors:
```python
DEFAULT_TAGS = [
    {"name": "home improvement", "color": "#3b82f6"},
    {"name": "organizer", "color": "#06b6d4"},
    {"name": "props", "color": "#8b5cf6"},
    {"name": "cosplay", "color": "#ec4899"},
    {"name": "tactical", "color": "#ef4444"},
    {"name": "gridfinity", "color": "#10b981"},
    {"name": "phone mount", "color": "#f59e0b"},
    {"name": "bathroom", "color": "#6366f1"},
]
```

---

## Evaluation Criteria

Each submission will be scored on a 1-10 scale in these categories:

1. **Does it run?** (Pass/Fail) — Application starts without errors
2. **API correctness** (1-10) — All endpoints work as specified, proper status codes, validation
3. **UI completeness** (1-10) — All views implemented, interactions work, responsive
4. **UI polish** (1-10) — Visual quality, dark theme, consistent styling, animations, empty states
5. **Code quality** (1-10) — Clean structure, proper error handling, no dead code, readable
6. **Data integrity** (1-10) — Proper FK relationships, cascading deletes, no orphaned records
7. **Search and filtering** (1-10) — Tag filter, text search, sort options all work correctly
8. **Edge cases** (1-10) — Empty states, long titles, special characters, rapid clicking

Total possible: 70 points + the pass/fail gate.

---

*Challenge spec written by XO Milo for the Starship Crucible Local AI Hackathon, 2026-03-02*
