"""
MiniDB Demo Web Application

A task manager dashboard that demonstrates CRUD operations using MiniDB.
"""

from fastapi import FastAPI, Request, Form, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pathlib import Path
import sys

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from minidb.storage import Database
from minidb.parser import Parser, ParseError
from minidb.executor import Executor
from minidb.types import Column, DataType

app = FastAPI(title="MiniDB Demo - Task Manager Dashboard")

# Setup templates
templates_dir = Path(__file__).parent / "templates"
templates = Jinja2Templates(directory=str(templates_dir))

# Initialize database
db = Database("demo_tasks", Path(__file__).parent / "data")
executor = Executor(db)

# Load existing data or create table
if not db.load():
    # Create tasks table
    columns = [
        Column("id", DataType.INTEGER, primary_key=True),
        Column("title", DataType.TEXT),
        Column("description", DataType.TEXT, nullable=True),
        Column("completed", DataType.BOOLEAN),
        Column("priority", DataType.INTEGER),
    ]
    db.create_table("tasks", columns)
    db.save()


# ... imports remaining the same ...
from datetime import datetime, timedelta
import calendar

# ... existing initialization ...

# Global in-memory storage for recent activity (simple persistence for demo)
# In a real app, this would be a table in MiniDB
# Load logs from file or init
LOG_FILE = Path(__file__).parent / "data" / "activity_log.json"
import json

def load_logs():
    if LOG_FILE.exists():
        try:
            with open(LOG_FILE, "r") as f:
                return json.load(f)
        except:
            return []
    return []

def save_logs():
    with open(LOG_FILE, "w") as f:
        json.dump(ACTIVITY_LOG, f, default=str)

ACTIVITY_LOG = load_logs()
RECENT_QUERIES = []

def log_activity(action: str, details: str, icon_type: str = "info"):
    """Log an activity."""
    entry = {
        "action": action,
        "details": details,
        "time": datetime.now().strftime("%H:%M"),
        "timestamp": datetime.now().isoformat(),
        "type": icon_type
    }
    ACTIVITY_LOG.insert(0, entry)
    # Keep last 50 logs
    if len(ACTIVITY_LOG) > 50:
        ACTIVITY_LOG.pop()
    save_logs()

@app.post("/api/reset")
async def reset_database():
    """Reset the database to initial state."""
    global ACTIVITY_LOG
    # Drop all tables
    for name in db.table_names():
        db.drop_table(name)
    
    # Re-create tasks
    columns = [
        Column("id", DataType.INTEGER, primary_key=True),
        Column("title", DataType.TEXT),
        Column("description", DataType.TEXT, nullable=True),
        Column("completed", DataType.BOOLEAN),
        Column("priority", DataType.INTEGER),
    ]
    db.create_table("tasks", columns)
    db.save()
    
    # Clear logs
    ACTIVITY_LOG = []
    log_activity("System Reset", "Database cleared and re-initialized", "warning")
    
    return RedirectResponse(url="/", status_code=303)

def log_query(query: str, duration: float):
    """Log a recent query."""
    RECENT_QUERIES.insert(0, {
        "sql": query,
        "duration": f"{duration:.3f}s",
        "timestamp": datetime.now()
    })
    if len(RECENT_QUERIES) > 10:
        RECENT_QUERIES.pop()

def execute_sql(sql: str):
    """Execute SQL and return result."""
    import time
    start = time.time()
    try:
        stmt = Parser.parse_sql(sql)
        result = executor.execute(stmt)
        duration = time.time() - start
        
        # Log successful query
        log_query(sql, duration)
        
        # Log activity based on statement type
        sql_upper = sql.strip().upper()
        if sql_upper.startswith("CREATE"):
             log_activity("Table Created", f"Executed {sql[:20]}...", "success")
        elif sql_upper.startswith("INSERT"):
             log_activity("Data Inserted", f"Added row to table", "warning")
        elif sql_upper.startswith("UPDATE"):
             log_activity("Data Updated", f"Modified records", "info")
        elif sql_upper.startswith("DELETE"):
             log_activity("Data Deleted", f"Removed records", "danger")
        elif sql_upper.startswith("DROP"):
             log_activity("Table Dropped", f"Dropped table", "danger")
             
        return result
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


def get_table_info():
    """Get information about all tables."""
    table_info = []
    for name in db.table_names():
        table = db.get_table(name)
        if table:
            columns_info = []
            for col in table.columns:
                columns_info.append({
                    "name": col.name,
                    "type": col.data_type.value,
                    "primary_key": col.primary_key,
                    "unique": col.unique,
                    "nullable": col.nullable
                })
            table_info.append({
                "name": name,
                "rows": table.count(),
                "columns": columns_info
            })
    return table_info


def get_total_rows():
    """Get total row count across all tables."""
    total = 0
    for name in db.table_names():
        table = db.get_table(name)
        if table:
            total += table.count()
    return total

def get_calendar_data():
    """Generate calendar data for the current month."""
    now = datetime.now()
    cal = calendar.monthcalendar(now.year, now.month)
    month_name = now.strftime("%b %Y")
    today = now.day
    
    # Flatten and Pad
    # monthcalendar returns list of weeks (lists of 7 ints)
    # 0 means day belongs to another month
    
    return {
        "month": month_name,
        "weeks": cal,
        "today": today
    }

@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    """Home page - dashboard view."""
    try:
        result = execute_sql("SELECT * FROM tasks;")
        tasks = result.rows if result.success else []
        tasks.sort(key=lambda t: (t.get("completed", False), -(t.get("priority", 0) or 0)))
    except:
        tasks = []

    return templates.TemplateResponse("index.html", {
        "request": request,
        "tasks": tasks,
        "tables": get_table_info(),
        "total_rows": get_total_rows(),
        "calendar": get_calendar_data(),
        "activity_log": ACTIVITY_LOG,  # Pass full log
        "recent_queries": RECENT_QUERIES, # Pass full query history
        "message": None
    })


@app.post("/tasks/add")
async def add_task(
    title: str = Form(...),
    description: str = Form(""),
    priority: int = Form(1)
):
    """Add a new task."""
    # Get next ID
    result = execute_sql("SELECT id FROM tasks;")
    existing_ids = [r.get("id", 0) for r in result.rows] if result.rows else [0]
    next_id = max(existing_ids) + 1 if existing_ids else 1
    
    # Escape quotes in strings
    title = title.replace("'", "''")
    description = description.replace("'", "''")
    
    sql = f"INSERT INTO tasks VALUES ({next_id}, '{title}', '{description}', FALSE, {priority});"
    execute_sql(sql)
    db.save()
    
    return RedirectResponse(url="/", status_code=303)


@app.post("/tasks/{task_id}/toggle")
async def toggle_task(task_id: int):
    """Toggle task completion status."""
    # Get current status
    result = execute_sql(f"SELECT completed FROM tasks WHERE id = {task_id};")
    if not result.rows:
        raise HTTPException(status_code=404, detail="Task not found")
    
    current = result.rows[0].get("completed", False)
    new_status = "FALSE" if current else "TRUE"
    
    execute_sql(f"UPDATE tasks SET completed = {new_status} WHERE id = {task_id};")
    db.save()
    
    return RedirectResponse(url="/", status_code=303)


@app.post("/tasks/{task_id}/delete")
async def delete_task(task_id: int):
    """Delete a task."""
    execute_sql(f"DELETE FROM tasks WHERE id = {task_id};")
    db.save()
    
    return RedirectResponse(url="/", status_code=303)


@app.get("/sql")
async def sql_console():
    """Redirect to SPA SQL console."""
    return RedirectResponse(url="/#sql")


@app.get("/tables")
async def tables_page():
    """Redirect to SPA Tables view."""
    return RedirectResponse(url="/#tables")


# API Endpoints
@app.get("/api/tables")
async def api_list_tables():
    """API: List all tables."""
    return {"tables": get_table_info()}


@app.get("/api/tasks")
async def api_list_tasks():
    """API: List all tasks."""
    result = execute_sql("SELECT * FROM tasks;")
    return {"tasks": result.rows if result.success else []}


@app.post("/api/sql")
async def api_execute_sql(sql: str = Form(...)):
    """API: Execute raw SQL."""
    try:
        result = execute_sql(sql)
        db.save()
        return {
            "success": result.success,
            "message": result.message,
            "rows": result.rows,
            "columns": result.columns,
            "row_count": result.row_count
        }
    except HTTPException as e:
        return {
            "success": False,
            "message": e.detail,
            "rows": [],
            "columns": [],
            "row_count": 0
        }


@app.get("/api/schema/{table_name}")
async def api_get_schema(table_name: str):
    """API: Get table schema."""
    table = db.get_table(table_name)
    if not table:
        raise HTTPException(status_code=404, detail="Table not found")
    
    return {
        "name": table.name,
        "columns": [col.to_dict() for col in table.columns],
        "row_count": table.count()
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
