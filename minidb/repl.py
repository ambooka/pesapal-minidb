"""
MiniDB Interactive REPL

Command-line interface for interacting with MiniDB.
"""

import sys
import readline  # For command history
from typing import Optional

from .storage import Database
from .parser import Parser, ParseError
from .executor import Executor, ExecuteResult
from .tokenizer import TokenizerError


class REPL:
    """Interactive Read-Eval-Print Loop for MiniDB."""
    
    COMMANDS = {
        ".help": "Show this help message",
        ".tables": "List all tables",
        ".schema [table]": "Show schema for table (or all tables)",
        ".save [file]": "Save database to file",
        ".load [file]": "Load database from file",
        ".clear": "Clear screen",
        ".exit": "Exit the REPL",
        ".quit": "Exit the REPL",
    }
    
    def __init__(self, db_name: str = "minidb", data_dir: Optional[str] = None):
        self.db = Database(db_name, data_dir)
        self.executor = Executor(self.db)
        self.running = False
        
        # Try to load existing database
        if self.db.load():
            print(f"Loaded existing database from {self.db.data_dir / f'{db_name}.json'}")
    
    def run(self) -> None:
        """Run the REPL loop."""
        self.running = True
        self._print_welcome()
        
        buffer = ""
        
        while self.running:
            try:
                prompt = "MiniDB> " if not buffer else "     -> "
                line = input(prompt)
                
                # Handle dot commands
                if not buffer and line.strip().startswith("."):
                    self._handle_command(line.strip())
                    continue
                
                buffer += line
                
                # Check if statement is complete (ends with semicolon)
                if buffer.strip().endswith(";"):
                    self._execute_sql(buffer.strip())
                    buffer = ""
                else:
                    buffer += " "
                    
            except EOFError:
                print()
                self._handle_command(".exit")
            except KeyboardInterrupt:
                print("\nUse .exit to quit")
                buffer = ""
    
    def _print_welcome(self) -> None:
        """Print welcome message."""
        print("""
╔═══════════════════════════════════════════════════╗
║                    MiniDB v1.0                     ║
║        A Simple RDBMS for Learning                 ║
║        Pesapal Junior Dev Challenge '26            ║
╠═══════════════════════════════════════════════════╣
║  Type .help for commands, .exit to quit           ║
║  SQL statements must end with semicolon (;)       ║
╚═══════════════════════════════════════════════════╝
""")
    
    def _handle_command(self, cmd: str) -> None:
        """Handle a dot command."""
        parts = cmd.split(maxsplit=1)
        command = parts[0].lower()
        arg = parts[1] if len(parts) > 1 else None
        
        if command in (".exit", ".quit"):
            self._cmd_exit()
        elif command == ".help":
            self._cmd_help()
        elif command == ".tables":
            self._cmd_tables()
        elif command == ".schema":
            self._cmd_schema(arg)
        elif command == ".save":
            self._cmd_save(arg)
        elif command == ".load":
            self._cmd_load(arg)
        elif command == ".clear":
            self._cmd_clear()
        else:
            print(f"Unknown command: {command}")
            print("Type .help for available commands")
    
    def _cmd_exit(self) -> None:
        """Exit the REPL."""
        # Auto-save on exit
        try:
            path = self.db.save()
            print(f"Database saved to {path}")
        except Exception as e:
            print(f"Warning: Could not save database: {e}")
        
        print("Goodbye!")
        self.running = False
    
    def _cmd_help(self) -> None:
        """Show help message."""
        print("\nAvailable commands:")
        for cmd, desc in self.COMMANDS.items():
            print(f"  {cmd:<20} {desc}")
        print("\nSQL statements:")
        print("  CREATE TABLE name (col1 TYPE, col2 TYPE [PRIMARY KEY] [UNIQUE]);")
        print("  INSERT INTO table VALUES (val1, val2, ...);")
        print("  SELECT * FROM table [WHERE condition];")
        print("  SELECT col1, col2 FROM table WHERE col = value;")
        print("  UPDATE table SET col = value WHERE condition;")
        print("  DELETE FROM table WHERE condition;")
        print("  SELECT * FROM t1 JOIN t2 ON t1.id = t2.fk;")
        print()
    
    def _cmd_tables(self) -> None:
        """List all tables."""
        tables = self.db.table_names()
        if not tables:
            print("No tables.")
        else:
            for name in tables:
                table = self.db.get_table(name)
                print(f"  {name} ({table.count()} rows)")
    
    def _cmd_schema(self, table_name: Optional[str] = None) -> None:
        """Show schema."""
        if table_name:
            table = self.db.get_table(table_name)
            if not table:
                print(f"Table '{table_name}' not found.")
                return
            print(table.schema_string())
        else:
            for name in self.db.table_names():
                table = self.db.get_table(name)
                print(table.schema_string())
                print()
    
    def _cmd_save(self, filename: Optional[str] = None) -> None:
        """Save database."""
        try:
            path = self.db.save(filename)
            print(f"Database saved to {path}")
        except Exception as e:
            print(f"Error saving database: {e}")
    
    def _cmd_load(self, filename: Optional[str] = None) -> None:
        """Load database."""
        try:
            if self.db.load(filename):
                print(f"Database loaded from {self.db.data_dir / (filename or f'{self.db.name}.json')}")
            else:
                print("Database file not found.")
        except Exception as e:
            print(f"Error loading database: {e}")
    
    def _cmd_clear(self) -> None:
        """Clear screen."""
        print("\033[2J\033[H", end="")
    
    def _execute_sql(self, sql: str) -> None:
        """Execute a SQL statement."""
        try:
            # Parse
            stmt = Parser.parse_sql(sql)
            
            # Execute
            result = self.executor.execute(stmt)
            
            # Print result
            self._print_result(result)
            
        except TokenizerError as e:
            print(f"Tokenizer Error: {e}")
        except ParseError as e:
            print(f"Parse Error: {e}")
        except Exception as e:
            print(f"Error: {e}")
    
    def _print_result(self, result: ExecuteResult) -> None:
        """Print execution result."""
        if not result.success:
            print(f"Error: {result.message}")
            return
        
        if result.rows:
            self._print_table(result.rows, result.columns)
        
        print(result.message)
    
    def _print_table(self, rows: list[dict], columns: list[str]) -> None:
        """Print rows as a formatted table."""
        if not rows:
            return
        
        # Calculate column widths
        widths = {col: len(col) for col in columns}
        for row in rows:
            for col in columns:
                val = str(row.get(col, "NULL"))
                widths[col] = max(widths[col], len(val))
        
        # Print header
        header = " | ".join(col.ljust(widths[col]) for col in columns)
        separator = "-+-".join("-" * widths[col] for col in columns)
        
        print(f"+{separator.replace('-+-', '-+-')}+".replace(' ', '-'))
        print(f"| {header} |")
        print(f"+{separator.replace('-+-', '-+-')}+".replace(' ', '-'))
        
        # Print rows
        for row in rows:
            values = []
            for col in columns:
                val = row.get(col)
                val_str = "NULL" if val is None else str(val)
                values.append(val_str.ljust(widths[col]))
            print(f"| {' | '.join(values)} |")
        
        print(f"+{separator.replace('-+-', '-+-')}+".replace(' ', '-'))
        print()


def main():
    """Entry point for REPL."""
    import argparse
    
    parser = argparse.ArgumentParser(description="MiniDB - A Simple RDBMS")
    parser.add_argument("--db", default="minidb", help="Database name")
    parser.add_argument("--data-dir", default=None, help="Data directory")
    parser.add_argument("-e", "--execute", help="Execute SQL and exit")
    
    args = parser.parse_args()
    
    repl = REPL(args.db, args.data_dir)
    
    if args.execute:
        repl._execute_sql(args.execute)
    else:
        repl.run()


if __name__ == "__main__":
    main()
