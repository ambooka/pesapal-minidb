"""
MiniDB Test Suite

Tests for tokenizer, parser, storage, and executor.
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import pytest
from minidb.tokenizer import Tokenizer, TokenType
from minidb.parser import Parser, CreateTableStmt, InsertStmt, SelectStmt, UpdateStmt, DeleteStmt
from minidb.storage import Database, Table
from minidb.executor import Executor
from minidb.types import Column, DataType


class TestTokenizer:
    """Tests for SQL tokenizer."""
    
    def test_basic_select(self):
        tokens = Tokenizer("SELECT * FROM users;").tokenize()
        assert tokens[0].type == TokenType.SELECT
        assert tokens[1].type == TokenType.STAR
        assert tokens[2].type == TokenType.FROM
        assert tokens[3].type == TokenType.IDENTIFIER
        assert tokens[3].value == "users"
    
    def test_string_literal(self):
        tokens = Tokenizer("'hello world'").tokenize()
        assert tokens[0].type == TokenType.STRING
        assert tokens[0].value == "hello world"
    
    def test_number_literal(self):
        tokens = Tokenizer("42 3.14").tokenize()
        assert tokens[0].type == TokenType.NUMBER
        assert tokens[0].value == "42"
        assert tokens[1].type == TokenType.NUMBER
        assert tokens[1].value == "3.14"
    
    def test_operators(self):
        tokens = Tokenizer("= != < > <= >=").tokenize()
        assert tokens[0].type == TokenType.EQUALS
        assert tokens[1].type == TokenType.NOT_EQUALS
        assert tokens[2].type == TokenType.LESS_THAN
        assert tokens[3].type == TokenType.GREATER_THAN
        assert tokens[4].type == TokenType.LESS_EQUAL
        assert tokens[5].type == TokenType.GREATER_EQUAL


class TestParser:
    """Tests for SQL parser."""
    
    def test_create_table(self):
        stmt = Parser.parse_sql("CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT);")
        assert isinstance(stmt, CreateTableStmt)
        assert stmt.table_name == "users"
        assert len(stmt.columns) == 2
        assert stmt.columns[0].name == "id"
        assert stmt.columns[0].primary_key == True
    
    def test_insert(self):
        stmt = Parser.parse_sql("INSERT INTO users VALUES (1, 'Alice');")
        assert isinstance(stmt, InsertStmt)
        assert stmt.table_name == "users"
        assert stmt.values == [1, "Alice"]
    
    def test_select(self):
        stmt = Parser.parse_sql("SELECT * FROM users WHERE id = 1;")
        assert isinstance(stmt, SelectStmt)
        assert stmt.table_name == "users"
        assert stmt.columns == ["*"]
        assert stmt.where is not None
    
    def test_update(self):
        stmt = Parser.parse_sql("UPDATE users SET name = 'Bob' WHERE id = 1;")
        assert isinstance(stmt, UpdateStmt)
        assert stmt.table_name == "users"
        assert stmt.updates == {"name": "Bob"}
    
    def test_delete(self):
        stmt = Parser.parse_sql("DELETE FROM users WHERE id = 1;")
        assert isinstance(stmt, DeleteStmt)
        assert stmt.table_name == "users"


class TestStorage:
    """Tests for storage engine."""
    
    def test_create_table(self):
        db = Database("test")
        columns = [
            Column("id", DataType.INTEGER, primary_key=True),
            Column("name", DataType.TEXT),
        ]
        table = db.create_table("users", columns)
        assert table.name == "users"
        assert len(table.columns) == 2
    
    def test_insert_and_select(self):
        db = Database("test")
        columns = [
            Column("id", DataType.INTEGER, primary_key=True),
            Column("name", DataType.TEXT),
        ]
        table = db.create_table("users", columns)
        
        table.insert({"id": 1, "name": "Alice"})
        table.insert({"id": 2, "name": "Bob"})
        
        rows = table.select()
        assert len(rows) == 2
        assert rows[0]["name"] == "Alice"
        assert rows[1]["name"] == "Bob"
    
    def test_primary_key_constraint(self):
        db = Database("test")
        columns = [Column("id", DataType.INTEGER, primary_key=True)]
        table = db.create_table("items", columns)
        
        table.insert({"id": 1})
        
        with pytest.raises(Exception):  # Should raise on duplicate
            table.insert({"id": 1})
    
    def test_update(self):
        db = Database("test")
        columns = [
            Column("id", DataType.INTEGER, primary_key=True),
            Column("name", DataType.TEXT),
        ]
        table = db.create_table("users", columns)
        table.insert({"id": 1, "name": "Alice"})
        
        count = table.update({"name": "Updated"}, where=lambda r: r["id"] == 1)
        assert count == 1
        
        rows = table.select(where=lambda r: r["id"] == 1)
        assert rows[0]["name"] == "Updated"
    
    def test_delete(self):
        db = Database("test")
        columns = [Column("id", DataType.INTEGER, primary_key=True)]
        table = db.create_table("items", columns)
        table.insert({"id": 1})
        table.insert({"id": 2})
        
        count = table.delete(where=lambda r: r["id"] == 1)
        assert count == 1
        assert table.count() == 1


class TestExecutor:
    """Tests for query executor."""
    
    def setup_method(self):
        self.db = Database("test_exec")
        self.executor = Executor(self.db)
    
    def test_full_crud_flow(self):
        # Create table
        result = self.executor.execute(
            Parser.parse_sql("CREATE TABLE products (id INTEGER PRIMARY KEY, name TEXT, price REAL);")
        )
        assert result.success
        assert "created" in result.message.lower()
        
        # Insert
        result = self.executor.execute(
            Parser.parse_sql("INSERT INTO products VALUES (1, 'Widget', 9.99);")
        )
        assert result.success
        assert result.row_count == 1
        
        # Select
        result = self.executor.execute(
            Parser.parse_sql("SELECT * FROM products;")
        )
        assert result.success
        assert len(result.rows) == 1
        assert result.rows[0]["name"] == "Widget"
        
        # Update
        result = self.executor.execute(
            Parser.parse_sql("UPDATE products SET price = 12.99 WHERE id = 1;")
        )
        assert result.success
        assert result.row_count == 1
        
        # Verify update
        result = self.executor.execute(
            Parser.parse_sql("SELECT price FROM products WHERE id = 1;")
        )
        assert result.rows[0]["price"] == 12.99
        
        # Delete
        result = self.executor.execute(
            Parser.parse_sql("DELETE FROM products WHERE id = 1;")
        )
        assert result.success
        assert result.row_count == 1
        
        # Verify deletion
        result = self.executor.execute(
            Parser.parse_sql("SELECT * FROM products;")
        )
        assert len(result.rows) == 0


class TestJoin:
    """Tests for JOIN operations."""
    
    def setup_method(self):
        self.db = Database("test_join")
        self.executor = Executor(self.db)
        
        # Create users table
        self.executor.execute(
            Parser.parse_sql("CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT);")
        )
        self.executor.execute(Parser.parse_sql("INSERT INTO users VALUES (1, 'Alice');"))
        self.executor.execute(Parser.parse_sql("INSERT INTO users VALUES (2, 'Bob');"))
        
        # Create orders table
        self.executor.execute(
            Parser.parse_sql("CREATE TABLE orders (id INTEGER PRIMARY KEY, user_id INTEGER, total REAL);")
        )
        self.executor.execute(Parser.parse_sql("INSERT INTO orders VALUES (1, 1, 100.0);"))
        self.executor.execute(Parser.parse_sql("INSERT INTO orders VALUES (2, 1, 50.0);"))
        self.executor.execute(Parser.parse_sql("INSERT INTO orders VALUES (3, 2, 75.0);"))
    
    def test_inner_join(self):
        result = self.executor.execute(
            Parser.parse_sql(
                "SELECT u.name, o.total FROM users u JOIN orders o ON u.id = o.user_id;"
            )
        )
        assert result.success
        assert len(result.rows) == 3
        
        # Check that Alice has 2 orders and Bob has 1
        alice_orders = [r for r in result.rows if "Alice" in str(r.values())]
        bob_orders = [r for r in result.rows if "Bob" in str(r.values())]
        assert len(alice_orders) == 2
        assert len(bob_orders) == 1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
