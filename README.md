# MiniDB - Premium RDBMS & Dashboard

![MiniDB Banner](https://placehold.co/1200x400/dd6b20/ffffff?text=MiniDB+Premium+Dashboard)

A robust, educational Relational Database Management System built for the **Pesapal Junior Dev Challenge 2026**.
Now featuring a **Premium Single-Page Application (SPA)** dashboard for real-time management.

## 🌟 Key Features

### Core Database Engine
- **Custom SQL Parser**: Hand-written recursive descent parser for robust SQL support.
- **B-Tree Indexing**: Efficient primary key and unique constraint enforcement.
- **Persistent Storage**: Valid JSON-based persistence ensuring data survives restarts.
- **Advanced Querying**:
    - `INNER JOIN` support across tables.
    - `LIKE` operator for pattern matching (regex-powered).
    - Complex `WHERE` clauses with nested conditions.

### 🚀 Premium Dashboard (SPA)
The new web interface is a fully responsive Single-Page Application:
- **Instant Navigation**: Switch between Dashboard, Tables, SQL Console, and Settings without page reloads.
- **Real-Time Analytics**:
    - **Activity Log**: Watch database operations (INSERT, DELETE, etc.) happen in real-time.
    - **Storage Stats**: Visual progress bars and row counts.
- **Interactive SQL Console**: Terminal-like experience with command history and tabular results.
- **Theme Support**: Built-in 🌙 **Dark Mode** and ☀️ **Light Mode**.
- **Task Manager**: A built-in demo app showing CRUD operations with a "To-Do" UI.

---

## 📸 Visual Tour

### 1. The Dashboard
**Premium Interface**: Real-time stats, task management, and calendar.
![Dashboard](screenshots/dashboard.jpeg)

### 2. SQL Console
**Interactive Terminal**: Execute queries with syntax highlighting and instant results.
![SQL Console](screenshots/console.jpeg)

### 3. Schema Inspector
**Tables View**: clean card-based layout to explore your database structure.
![Tables](screenshots/tables.jpeg)

### 4. Other Views
| History | Settings |
|:---:|:---:|
| ![History](screenshots/history.jpeg) | ![Settings](screenshots/settings.jpeg) |

*Also available: **Dark Mode** support and **Floating Action Button** for adding tasks.*

---

## 🚀 Quick Start

### Local Development

1. **Install Dependencies**
   ```bash
   pip install -r requirements.txt
   ```

2. **Run the Dashboard (Recommended)**
   ```bash
   uvicorn demo_app.main:app --reload --port 8080
   ```
   Visit: [http://localhost:8080](http://localhost:8080)

3. **Run the CLI REPL**
   ```bash
   python main.py
   ```
   Try: `MiniDB> SELECT * FROM tasks;`

---

## ☁️ Deployment Ready

MiniDB is configured for standard Python hosting (Heroku, Render, DigitalOcean).

1. **Procfile Included**: `web: gunicorn demo_app.main:app ...`
2. **Dependencies Frozen**: All requirements in `requirements.txt`.
3. **Environment**: Handles port binding automatically.

**Deploy to Render/Heroku:**
1. Connect GitHub repo.
2. Select "Web Service".
3. Build Command: `pip install -r requirements.txt`
4. Start Command: `gunicorn demo_app.main:app -w 4 -k uvicorn.workers.UvicornWorker`

---

## 🛠 Supported SQL Syntax

### Operations
```sql
CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT UNIQUE, active BOOLEAN);

INSERT INTO users VALUES (1, 'Alice', TRUE);

SELECT * FROM users WHERE name LIKE 'Al%';

UPDATE users SET active = FALSE WHERE id = 1;

DELETE FROM users WHERE id = 1;

DROP TABLE users;
```

### Joins
```sql
SELECT users.name, orders.total 
FROM users 
JOIN orders ON users.id = orders.user_id;
```

---

## 📁 Project Structure

```bash
pesapal-minidb/
├── minidb/             # Core Database Engine
│   ├── tokenizer.py    # Lexical Analysis
│   ├── parser.py       # AST Generation
│   ├── executor.py     # Query Execution Logic
│   └── storage.py      # B-Tree & Persistence
├── demo_app/           # Premium Web Dashboard
│   ├── main.py         # FastAPI Backend
│   └── templates/      # SPA HTML/JS
├── data/               # Persistent Storage
├── tests/              # Pytest Suite
├── Procfile            # Deployment Config
└── main.py             # CLI Entry Point
```

## Author
**Abdulrahman Ambooka**  
Built with ❤️ for Pesapal.
