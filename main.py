#!/usr/bin/env python3
"""
MiniDB - A Simple RDBMS

Entry point for the interactive REPL.

Usage:
    python main.py              # Start interactive REPL
    python main.py -e "SQL"     # Execute SQL and exit
    python main.py --db mydb    # Use specific database name

Author: Abdulrahman Ambooka
For: Pesapal Junior Dev Challenge '26
"""

from minidb.repl import main

if __name__ == "__main__":
    main()
