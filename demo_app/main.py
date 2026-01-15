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


def execute_sql(sql: str):
    """Execute SQL and return result."""
    try:
        stmt = Parser.parse_sql(sql)
        result = executor.execute(stmt)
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


@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    """Home page - dashboard view."""
    result = execute_sql("SELECT * FROM tasks;")
    tasks = result.rows if result.success else []
    
    # Sort by priority (high to low) then by completion status
    tasks.sort(key=lambda t: (t.get("completed", False), -(t.get("priority", 0) or 0)))
    
    return templates.TemplateResponse("index.html", {
        "request": request,
        "tasks": tasks,
        "tables": get_table_info(),
        "total_rows": get_total_rows(),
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
            else:
                # Save database after any successful query
                db.save()
        except HTTPException as e:
            error = e.detail
        except Exception as e:
            error = str(e)
    
    return templates.TemplateResponse("sql.html", {
        "request": request,
        "query": query,
        "result": result,
        "error": error,
        "tables": get_table_info()
    })


@app.get("/tables", response_class=HTMLResponse)
async def tables_page(request: Request):
    """Tables management page."""
    return templates.TemplateResponse("index.html", {
        "request": request,
        "tasks": [],
        "tables": get_table_info(),
        "total_rows": get_total_rows(),
        "message": None
    })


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
