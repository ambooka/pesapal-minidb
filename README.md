# MiniDB - Simple RDBMS

A minimal relational database management system built for the Pesapal Junior Dev Challenge '26.

## Features

- **SQL Parser**: CREATE TABLE, INSERT, SELECT, UPDATE, DELETE
- **WHERE Clauses**: Filter with conditions (=, !=, <, >, <=, >=)
- **JOIN Support**: INNER JOIN between tables
- **Indexing**: Primary key and unique constraint enforcement
- **Persistence**: JSON-based file storage
- **Interactive REPL**: Command-line interface with dot commands
- **Demo Web App**: FastAPI-based task manager

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Run the REPL
python main.py

# Run the demo web app
uvicorn demo_app.main:app --reload
```

## REPL Usage

```sql
MiniDB> CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT, email TEXT UNIQUE);
Table 'users' created.

MiniDB> INSERT INTO users VALUES (1, 'Alice', 'alice@example.com');
1 row inserted.

MiniDB> SELECT * FROM users;
+----+-------+-------------------+
| id | name  | email             |
+----+-------+-------------------+
| 1  | Alice | alice@example.com |
+----+-------+-------------------+

MiniDB> .tables
users

MiniDB> .exit
```

## Supported SQL

### Data Definition
```sql
CREATE TABLE table_name (
    column1 TYPE [PRIMARY KEY],
    column2 TYPE [UNIQUE],
    ...
);

DROP TABLE table_name;
```

### Data Manipulation
```sql
INSERT INTO table_name VALUES (val1, val2, ...);
INSERT INTO table_name (col1, col2) VALUES (val1, val2);

SELECT * FROM table_name;
SELECT col1, col2 FROM table_name WHERE condition;

UPDATE table_name SET col1 = val1 WHERE condition;

DELETE FROM table_name WHERE condition;
```

### Joins
```sql
SELECT t1.col, t2.col 
FROM table1 t1 
JOIN table2 t2 ON t1.id = t2.foreign_id;
```

## Data Types

| Type    | Description        |
|---------|-------------------|
| INTEGER | Whole numbers      |
| TEXT    | Strings            |
| REAL    | Floating point     |
| BOOLEAN | TRUE/FALSE         |

## Architecture

```
┌─────────────────────────────────┐
│         REPL / API              │
├─────────────────────────────────┤
│        SQL Parser               │
│   (Tokenizer → Parser → AST)    │
├─────────────────────────────────┤
│       Query Executor            │
├─────────────────────────────────┤
│       Storage Engine            │
│  (Tables, Indexes, Persistence) │
└─────────────────────────────────┘
```

## Project Structure

```
pesapal-minidb/
├── minidb/
│   ├── __init__.py
│   ├── tokenizer.py    # SQL tokenization
│   ├── parser.py       # SQL parsing to AST
│   ├── executor.py     # Query execution
│   ├── storage.py      # Table/database storage
│   ├── types.py        # Data type definitions
│   └── repl.py         # Interactive REPL
├── demo_app/
│   ├── main.py         # FastAPI application
│   ├── templates/      # HTML templates
│   └── static/         # CSS/JS assets
├── tests/
│   └── test_minidb.py  # Test suite
├── main.py             # REPL entry point
├── requirements.txt
└── README.md
```

## Author

Abdulrahman Ambooka - [GitHub](https://github.com/ambooka)

## License

MIT License
