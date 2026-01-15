"""
MiniDB Query Executor

Executes parsed SQL statements against the database.
"""

import re
from typing import Any, Optional, Callable
from .storage import Database, Table, StorageError
from .types import Column, DataType
from .parser import (
    CreateTableStmt, DropTableStmt, InsertStmt, SelectStmt,
    UpdateStmt, DeleteStmt, BinaryOp, ColumnRef, JoinClause
)


class ExecuteError(Exception):
    """Error during query execution."""
    pass


class ExecuteResult:
    """Result of executing a SQL statement."""
    
    def __init__(
        self,
        success: bool = True,
        message: str = "",
        rows: Optional[list[dict]] = None,
        columns: Optional[list[str]] = None,
        row_count: int = 0
    ):
        self.success = success
        self.message = message
        self.rows = rows or []
        self.columns = columns or []
        self.row_count = row_count
    
    def __repr__(self) -> str:
        if self.rows:
            return f"ExecuteResult(rows={len(self.rows)}, columns={self.columns})"
        return f"ExecuteResult({self.message})"


class Executor:
    """Executes SQL statements against a database."""
    
    def __init__(self, database: Database):
        self.db = database
    
    def execute(self, stmt: Any) -> ExecuteResult:
        """Execute a parsed SQL statement."""
        try:
            if isinstance(stmt, CreateTableStmt):
                return self._execute_create(stmt)
            elif isinstance(stmt, DropTableStmt):
                return self._execute_drop(stmt)
            elif isinstance(stmt, InsertStmt):
                return self._execute_insert(stmt)
            elif isinstance(stmt, SelectStmt):
                return self._execute_select(stmt)
            elif isinstance(stmt, UpdateStmt):
                return self._execute_update(stmt)
            elif isinstance(stmt, DeleteStmt):
                return self._execute_delete(stmt)
            else:
                raise ExecuteError(f"Unknown statement type: {type(stmt).__name__}")
        except (StorageError, ExecuteError) as e:
            return ExecuteResult(success=False, message=str(e))
    
    def _execute_create(self, stmt: CreateTableStmt) -> ExecuteResult:
        """Execute CREATE TABLE."""
        columns = []
        for col_def in stmt.columns:
            col = Column(
                name=col_def.name,
                data_type=DataType.from_string(col_def.data_type),
                primary_key=col_def.primary_key,
                unique=col_def.unique,
                nullable=col_def.nullable
            )
            columns.append(col)
        
        self.db.create_table(stmt.table_name, columns)
        return ExecuteResult(message=f"Table '{stmt.table_name}' created.")
    
    def _execute_drop(self, stmt: DropTableStmt) -> ExecuteResult:
        """Execute DROP TABLE."""
        self.db.drop_table(stmt.table_name)
        return ExecuteResult(message=f"Table '{stmt.table_name}' dropped.")
    
    def _execute_insert(self, stmt: InsertStmt) -> ExecuteResult:
        """Execute INSERT."""
        table = self.db.get_table(stmt.table_name)
        if not table:
            raise ExecuteError(f"Table '{stmt.table_name}' does not exist")
        
        # Map values to columns
        if stmt.columns:
            if len(stmt.columns) != len(stmt.values):
                raise ExecuteError(f"Column count ({len(stmt.columns)}) doesn't match value count ({len(stmt.values)})")
            values = dict(zip(stmt.columns, stmt.values))
        else:
            if len(table.column_names) != len(stmt.values):
                raise ExecuteError(f"Column count ({len(table.column_names)}) doesn't match value count ({len(stmt.values)})")
            values = dict(zip(table.column_names, stmt.values))
        
        table.insert(values)
        return ExecuteResult(message="1 row inserted.", row_count=1)
    
    def _execute_select(self, stmt: SelectStmt) -> ExecuteResult:
        """Execute SELECT."""
        table = self.db.get_table(stmt.table_name)
        if not table:
            raise ExecuteError(f"Table '{stmt.table_name}' does not exist")
        
        # Handle JOINs
        if stmt.joins:
            return self._execute_select_with_join(stmt, table)
        
        # Build WHERE condition
        where_fn = None
        if stmt.where:
            where_fn = self._build_condition(stmt.where)
        
        # Determine columns to select
        select_columns = None
        if stmt.columns != ["*"]:
            select_columns = []
            for col in stmt.columns:
                if isinstance(col, ColumnRef):
                    select_columns.append(col.name)
                else:
                    select_columns.append(col)
        
        rows = table.select(columns=select_columns, where=where_fn)
        
        # Apply ORDER BY
        if stmt.order_by:
            for col, direction in reversed(stmt.order_by):
                reverse = direction.upper() == "DESC"
                rows.sort(key=lambda r: (r.get(col) is None, r.get(col)), reverse=reverse)
        
        # Apply OFFSET
        if stmt.offset:
            rows = rows[stmt.offset:]
        
        # Apply LIMIT
        if stmt.limit:
            rows = rows[:stmt.limit]
        
        # Get column names for output
        if select_columns:
            columns = select_columns
        else:
            columns = table.column_names
        
        return ExecuteResult(
            rows=rows,
            columns=columns,
            row_count=len(rows),
            message=f"{len(rows)} row(s) returned."
        )
    
    def _execute_select_with_join(self, stmt: SelectStmt, left_table: Table) -> ExecuteResult:
        """Execute SELECT with JOIN."""
        # Get the right table
        join = stmt.joins[0]  # Support single JOIN for now
        right_table = self.db.get_table(join.table_name)
        if not right_table:
            raise ExecuteError(f"Table '{join.table_name}' does not exist")
        
        # Determine aliases
        left_alias = stmt.table_alias or stmt.table_name
        right_alias = join.table_alias or join.table_name
        
        # Build join condition
        result_rows = []
        
        for left_row in left_table.rows:
            if left_row is None:
                continue
            
            for right_row in right_table.rows:
                if right_row is None:
                    continue
                
                # Build combined row with aliases
                combined = {}
                for col in left_table.column_names:
                    combined[f"{left_alias}.{col}"] = left_row.get(col)
                    combined[col] = left_row.get(col)  # Also without alias
                
                for col in right_table.column_names:
                    combined[f"{right_alias}.{col}"] = right_row.get(col)
                    if col not in combined:  # Don't override if same column name
                        combined[col] = right_row.get(col)
                
                # Check join condition
                if self._evaluate_condition(join.condition, combined):
                    # Check WHERE condition
                    if stmt.where is None or self._evaluate_condition(stmt.where, combined):
                        result_rows.append(combined)
        
        # Project columns
        if stmt.columns == ["*"]:
            # All columns with alias prefix
            columns = [f"{left_alias}.{c}" for c in left_table.column_names]
            columns += [f"{right_alias}.{c}" for c in right_table.column_names]
        else:
            columns = []
            for col in stmt.columns:
                if isinstance(col, ColumnRef):
                    if col.table:
                        columns.append(f"{col.table}.{col.name}")
                    else:
                        columns.append(col.name)
                else:
                    columns.append(col)
        
        # Project only requested columns
        projected_rows = []
        for row in result_rows:
            projected = {}
            for col in columns:
                # Try with and without alias
                if col in row:
                    projected[col] = row[col]
                elif '.' in col:
                    _, simple_name = col.split('.', 1)
                    if simple_name in row:
                        projected[col] = row[simple_name]
            projected_rows.append(projected)
        
        return ExecuteResult(
            rows=projected_rows,
            columns=columns,
            row_count=len(projected_rows),
            message=f"{len(projected_rows)} row(s) returned."
        )
    
    def _execute_update(self, stmt: UpdateStmt) -> ExecuteResult:
        """Execute UPDATE."""
        table = self.db.get_table(stmt.table_name)
        if not table:
            raise ExecuteError(f"Table '{stmt.table_name}' does not exist")
        
        where_fn = None
        if stmt.where:
            where_fn = self._build_condition(stmt.where)
        
        count = table.update(stmt.updates, where=where_fn)
        return ExecuteResult(message=f"{count} row(s) updated.", row_count=count)
    
    def _execute_delete(self, stmt: DeleteStmt) -> ExecuteResult:
        """Execute DELETE."""
        table = self.db.get_table(stmt.table_name)
        if not table:
            raise ExecuteError(f"Table '{stmt.table_name}' does not exist")
        
        where_fn = None
        if stmt.where:
            where_fn = self._build_condition(stmt.where)
        
        count = table.delete(where=where_fn)
        return ExecuteResult(message=f"{count} row(s) deleted.", row_count=count)
    
    def _build_condition(self, condition: BinaryOp) -> Callable[[dict], bool]:
        """Build a callable condition from a BinaryOp AST node."""
        def evaluate(row: dict) -> bool:
            return self._evaluate_condition(condition, row)
        return evaluate
    
    def _evaluate_condition(self, condition: Any, row: dict) -> bool:
        """Evaluate a condition against a row."""
        if isinstance(condition, BinaryOp):
            left_val = self._get_value(condition.left, row)
            right_val = self._get_value(condition.right, row)
            op = condition.operator.upper()
            
            if op == "AND":
                return self._evaluate_condition(condition.left, row) and self._evaluate_condition(condition.right, row)
            elif op == "OR":
                return self._evaluate_condition(condition.left, row) or self._evaluate_condition(condition.right, row)
            elif op == "=":
                return left_val == right_val
            elif op in ("!=", "<>"):
                return left_val != right_val
            elif op == "<":
                return left_val is not None and right_val is not None and left_val < right_val
            elif op == ">":
                return left_val is not None and right_val is not None and left_val > right_val
            elif op == "<=":
                return left_val is not None and right_val is not None and left_val <= right_val
            elif op == ">=":
                return left_val is not None and right_val is not None and left_val >= right_val
            elif op == "LIKE":
                if left_val is None or right_val is None:
                    return False
                # Convert SQL LIKE pattern to Regex
                pattern = "^" + re.escape(str(right_val)).replace("%", ".*").replace("_", ".") + "$"
                return bool(re.match(pattern, str(left_val), re.IGNORECASE))
            else:
                raise ExecuteError(f"Unknown operator: {op}")
        
        return bool(condition)
    
    def _get_value(self, expr: Any, row: dict) -> Any:
        """Get the value of an expression."""
        if isinstance(expr, ColumnRef):
            # Try with table prefix first
            if expr.table:
                key = f"{expr.table}.{expr.name}"
                if key in row:
                    return row[key]
            # Try column name directly
            if expr.name in row:
                return row[expr.name]
            # Try case-insensitive
            for k, v in row.items():
                if k.lower() == expr.name.lower():
                    return v
                if '.' in k and k.split('.', 1)[1].lower() == expr.name.lower():
                    return v
            return None
        elif isinstance(expr, BinaryOp):
            # Nested expression - shouldn't happen in comparison context
            return expr
        else:
            # Literal value
            return expr
