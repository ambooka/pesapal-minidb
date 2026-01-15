"""
MiniDB Demo Web Application

A simple task manager that demonstrates CRUD operations using MiniDB.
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

app = FastAPI(title="MiniDB Demo - Task Manager")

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


def execute_sql(sql: str):
    """Execute SQL and return result."""
    try:
        stmt = Parser.parse_sql(sql)
        result = executor.execute(stmt)
        return result
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    """Home page - list all tasks."""
    result = execute_sql("SELECT * FROM tasks;")
    tasks = result.rows if result.success else []
    
    # Sort by priority (high to low) then by completion status
    tasks.sort(key=lambda t: (t.get("completed", False), -(t.get("priority", 0) or 0)))
    
    return templates.TemplateResponse("index.html", {
        "request": request,
        "tasks": tasks,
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


@app.get("/sql", response_class=HTMLResponse)
async def sql_console(request: Request, query: str = ""):
    """SQL console for raw queries."""
    result = None
    error = None
    
    if query:
        try:
            result = execute_sql(query)
            if not result.success:
                error = result.message
        except Exception as e:
            error = str(e)
    
    return templates.TemplateResponse("sql.html", {
        "request": request,
        "query": query,
        "result": result,
        "error": error
    })


@app.get("/api/tables")
async def list_tables():
    """API: List all tables."""
    return {"tables": db.table_names()}


@app.get("/api/tasks")
async def list_tasks():
    """API: List all tasks."""
    result = execute_sql("SELECT * FROM tasks;")
    return {"tasks": result.rows if result.success else []}


@app.post("/api/sql")
async def execute_raw_sql(sql: str = Form(...)):
    """API: Execute raw SQL."""
    result = execute_sql(sql)
    return {
        "success": result.success,
        "message": result.message,
        "rows": result.rows,
        "columns": result.columns,
        "row_count": result.row_count
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
