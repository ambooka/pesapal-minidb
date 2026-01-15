"""
MiniDB Storage Engine

Handles table storage, indexing, and persistence.
"""

import json
import os
from pathlib import Path
from typing import Any, Optional
from .types import Column, DataType


class StorageError(Exception):
    """Error in storage operations."""
    pass


class Table:
    """Represents a database table with schema and data."""
    
    def __init__(self, name: str, columns: list[Column]):
        self.name = name
        self.columns = columns
        self.column_names = [col.name for col in columns]
        self.rows: list[dict[str, Any]] = []
        
        # Indexes: column_name -> {value -> list of row indices}
        self.indexes: dict[str, dict[Any, list[int]]] = {}
        
        # Build indexes for primary key and unique columns
        for col in columns:
            if col.primary_key or col.unique:
                self.indexes[col.name] = {}
    
    def get_primary_key(self) -> Optional[Column]:
        """Get the primary key column if exists."""
        for col in self.columns:
            if col.primary_key:
                return col
        return None
    
    def get_column(self, name: str) -> Optional[Column]:
        """Get column by name."""
        for col in self.columns:
            if col.name.lower() == name.lower():
                return col
        return None
    
    def insert(self, values: dict[str, Any]) -> int:
        """Insert a row. Returns the row index."""
        # Validate and build the row
        row = {}
        
        for col in self.columns:
            if col.name in values:
                value = values[col.name]
            elif col.default is not None:
                value = col.default
            elif col.nullable:
                value = None
            else:
                raise StorageError(f"Missing value for non-nullable column '{col.name}'")
            
            # Type casting
            if value is not None:
                try:
                    value = col.data_type.cast(value)
                except TypeError as e:
                    raise StorageError(str(e))
            
            # Validate
            is_valid, error = col.validate(value)
            if not is_valid:
                raise StorageError(error)
            
            # Check unique constraints
            if col.name in self.indexes and value is not None:
                if value in self.indexes[col.name]:
                    constraint = "PRIMARY KEY" if col.primary_key else "UNIQUE"
                    raise StorageError(f"Duplicate value for {constraint} column '{col.name}': {value}")
            
            row[col.name] = value
        
        # Add row
        row_idx = len(self.rows)
        self.rows.append(row)
        
        # Update indexes
        for col_name, index in self.indexes.items():
            value = row.get(col_name)
            if value is not None:
                if value not in index:
                    index[value] = []
                index[value].append(row_idx)
        
        return row_idx
    
    def select(
        self,
        columns: Optional[list[str]] = None,
        where: Optional[callable] = None
    ) -> list[dict[str, Any]]:
        """Select rows matching the where condition."""
        result = []
        
        for row in self.rows:
            if row is None:  # Deleted row
                continue
            if where is None or where(row):
                if columns is None or columns == ["*"]:
                    result.append(row.copy())
                else:
                    result.append({col: row.get(col) for col in columns})
        
        return result
    
    def update(self, updates: dict[str, Any], where: Optional[callable] = None) -> int:
        """Update rows matching condition. Returns count of updated rows."""
        count = 0
        
        for idx, row in enumerate(self.rows):
            if row is None:
                continue
            if where is None or where(row):
                # Validate updates
                for col_name, value in updates.items():
                    col = self.get_column(col_name)
                    if col is None:
                        raise StorageError(f"Unknown column: {col_name}")
                    
                    # Type casting
                    if value is not None:
                        value = col.data_type.cast(value)
                    
                    # Validate
                    is_valid, error = col.validate(value)
                    if not is_valid:
                        raise StorageError(error)
                    
                    # Check unique constraints (excluding current row)
                    if col_name in self.indexes and value is not None:
                        existing = self.indexes[col_name].get(value, [])
                        if existing and idx not in existing:
                            constraint = "PRIMARY KEY" if col.primary_key else "UNIQUE"
                            raise StorageError(f"Duplicate value for {constraint} column '{col_name}': {value}")
                
                # Remove old index entries
                for col_name in self.indexes:
                    old_value = row.get(col_name)
                    if old_value is not None and old_value in self.indexes[col_name]:
                        self.indexes[col_name][old_value].remove(idx)
                        if not self.indexes[col_name][old_value]:
                            del self.indexes[col_name][old_value]
                
                # Apply updates
                for col_name, value in updates.items():
                    col = self.get_column(col_name)
                    if value is not None:
                        value = col.data_type.cast(value)
                    row[col_name] = value
                
                # Add new index entries
                for col_name in self.indexes:
                    new_value = row.get(col_name)
                    if new_value is not None:
                        if new_value not in self.indexes[col_name]:
                            self.indexes[col_name][new_value] = []
                        self.indexes[col_name][new_value].append(idx)
                
                count += 1
        
        return count
    
    def delete(self, where: Optional[callable] = None) -> int:
        """Delete rows matching condition. Returns count of deleted rows."""
        count = 0
        
        for idx, row in enumerate(self.rows):
            if row is None:
                continue
            if where is None or where(row):
                # Remove from indexes
                for col_name in self.indexes:
                    value = row.get(col_name)
                    if value is not None and value in self.indexes[col_name]:
                        self.indexes[col_name][value].remove(idx)
                        if not self.indexes[col_name][value]:
                            del self.indexes[col_name][value]
                
                self.rows[idx] = None  # Mark as deleted
                count += 1
        
        return count
    
    def count(self) -> int:
        """Count non-deleted rows."""
        return sum(1 for row in self.rows if row is not None)
    
    def to_dict(self) -> dict:
        """Serialize table to dictionary."""
        return {
            "name": self.name,
            "columns": [col.to_dict() for col in self.columns],
            "rows": [row for row in self.rows if row is not None],
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> "Table":
        """Deserialize table from dictionary."""
        columns = [Column.from_dict(col_data) for col_data in data["columns"]]
        table = cls(data["name"], columns)
        
        # Insert rows (rebuilds indexes)
        for row in data.get("rows", []):
            table.rows.append(row)
            # Rebuild indexes
            row_idx = len(table.rows) - 1
            for col_name in table.indexes:
                value = row.get(col_name)
                if value is not None:
                    if value not in table.indexes[col_name]:
                        table.indexes[col_name][value] = []
                    table.indexes[col_name][value].append(row_idx)
        
        return table
    
    def schema_string(self) -> str:
        """Get CREATE TABLE statement for this table."""
        col_defs = []
        for col in self.columns:
            parts = [col.name, col.data_type.value]
            if col.primary_key:
                parts.append("PRIMARY KEY")
            elif col.unique:
                parts.append("UNIQUE")
            if not col.nullable and not col.primary_key:
                parts.append("NOT NULL")
            col_defs.append(" ".join(parts))
        
        return f"CREATE TABLE {self.name} (\n  " + ",\n  ".join(col_defs) + "\n);"


class Database:
    """Represents a database with multiple tables."""
    
    def __init__(self, name: str = "minidb", data_dir: Optional[str] = None):
        self.name = name
        self.tables: dict[str, Table] = {}
        self.data_dir = Path(data_dir) if data_dir else Path.cwd() / "data"
    
    def create_table(self, name: str, columns: list[Column]) -> Table:
        """Create a new table."""
        if name.lower() in (t.lower() for t in self.tables):
            raise StorageError(f"Table '{name}' already exists")
        
        table = Table(name, columns)
        self.tables[name] = table
        return table
    
    def drop_table(self, name: str) -> bool:
        """Drop a table. Returns True if dropped."""
        for table_name in list(self.tables.keys()):
            if table_name.lower() == name.lower():
                del self.tables[table_name]
                return True
        raise StorageError(f"Table '{name}' does not exist")
    
    def get_table(self, name: str) -> Optional[Table]:
        """Get table by name (case-insensitive)."""
        for table_name, table in self.tables.items():
            if table_name.lower() == name.lower():
                return table
        return None
    
    def table_names(self) -> list[str]:
        """Get list of table names."""
        return list(self.tables.keys())
    
    def save(self, filename: Optional[str] = None) -> str:
        """Save database to JSON file."""
        if filename is None:
            filename = f"{self.name}.json"
        
        self.data_dir.mkdir(parents=True, exist_ok=True)
        filepath = self.data_dir / filename
        
        data = {
            "name": self.name,
            "tables": {name: table.to_dict() for name, table in self.tables.items()},
        }
        
        with open(filepath, "w") as f:
            json.dump(data, f, indent=2, default=str)
        
        return str(filepath)
    
    def load(self, filename: Optional[str] = None) -> bool:
        """Load database from JSON file."""
        if filename is None:
            filename = f"{self.name}.json"
        
        filepath = self.data_dir / filename
        
        if not filepath.exists():
            return False
        
        with open(filepath, "r") as f:
            data = json.load(f)
        
        self.name = data.get("name", self.name)
        self.tables = {}
        
        for name, table_data in data.get("tables", {}).items():
            self.tables[name] = Table.from_dict(table_data)
        
        return True
    
    def to_dict(self) -> dict:
        """Serialize database to dictionary."""
        return {
            "name": self.name,
            "tables": {name: table.to_dict() for name, table in self.tables.items()},
        }
