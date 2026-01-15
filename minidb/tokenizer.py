"""
MiniDB SQL Tokenizer

Converts SQL query strings into a stream of tokens for parsing.
"""

import re
from dataclasses import dataclass
from enum import Enum, auto
from typing import Iterator, Optional


class TokenType(Enum):
    """SQL token types."""
    # Keywords
    SELECT = auto()
    FROM = auto()
    WHERE = auto()
    INSERT = auto()
    INTO = auto()
    VALUES = auto()
    UPDATE = auto()
    SET = auto()
    DELETE = auto()
    CREATE = auto()
    DROP = auto()
    TABLE = auto()
    PRIMARY = auto()
    KEY = auto()
    UNIQUE = auto()
    NOT = auto()
    NULL = auto()
    AND = auto()
    OR = auto()
    JOIN = auto()
    INNER = auto()
    LEFT = auto()
    RIGHT = auto()
    ON = auto()
    AS = auto()
    ORDER = auto()
    BY = auto()
    ASC = auto()
    DESC = auto()
    LIMIT = auto()
    OFFSET = auto()
    TRUE = auto()
    FALSE = auto()
    LIKE = auto()
    
    # Data types
    INTEGER = auto()
    TEXT = auto()
    REAL = auto()
    BOOLEAN = auto()
    
    # Identifiers and literals
    IDENTIFIER = auto()
    NUMBER = auto()
    STRING = auto()
    
    # Operators
    EQUALS = auto()         # =
    NOT_EQUALS = auto()     # != or <>
    LESS_THAN = auto()      # <
    GREATER_THAN = auto()   # >
    LESS_EQUAL = auto()     # <=
    GREATER_EQUAL = auto()  # >=
    PLUS = auto()           # +
    MINUS = auto()          # -
    STAR = auto()           # *
    SLASH = auto()          # /
    
    # Punctuation
    COMMA = auto()          # ,
    SEMICOLON = auto()      # ;
    LPAREN = auto()         # (
    RPAREN = auto()         # )
    DOT = auto()            # .
    
    # Special
    EOF = auto()
    NEWLINE = auto()


@dataclass
class Token:
    """A single SQL token."""
    type: TokenType
    value: str
    line: int
    column: int
    
    def __repr__(self) -> str:
        return f"Token({self.type.name}, {self.value!r})"


# SQL keywords mapping
KEYWORDS = {
    "SELECT": TokenType.SELECT,
    "FROM": TokenType.FROM,
    "WHERE": TokenType.WHERE,
    "INSERT": TokenType.INSERT,
    "INTO": TokenType.INTO,
    "VALUES": TokenType.VALUES,
    "UPDATE": TokenType.UPDATE,
    "SET": TokenType.SET,
    "DELETE": TokenType.DELETE,
    "CREATE": TokenType.CREATE,
    "DROP": TokenType.DROP,
    "TABLE": TokenType.TABLE,
    "PRIMARY": TokenType.PRIMARY,
    "KEY": TokenType.KEY,
    "UNIQUE": TokenType.UNIQUE,
    "NOT": TokenType.NOT,
    "NULL": TokenType.NULL,
    "AND": TokenType.AND,
    "OR": TokenType.OR,
    "JOIN": TokenType.JOIN,
    "INNER": TokenType.INNER,
    "LEFT": TokenType.LEFT,
    "RIGHT": TokenType.RIGHT,
    "ON": TokenType.ON,
    "AS": TokenType.AS,
    "ORDER": TokenType.ORDER,
    "BY": TokenType.BY,
    "ASC": TokenType.ASC,
    "DESC": TokenType.DESC,
    "LIMIT": TokenType.LIMIT,
    "OFFSET": TokenType.OFFSET,
    "TRUE": TokenType.TRUE,
    "FALSE": TokenType.FALSE,
    "INTEGER": TokenType.INTEGER,
    "INT": TokenType.INTEGER,
    "TEXT": TokenType.TEXT,
    "VARCHAR": TokenType.TEXT,
    "STRING": TokenType.TEXT,
    "REAL": TokenType.REAL,
    "FLOAT": TokenType.REAL,
    "DOUBLE": TokenType.REAL,
    "BOOLEAN": TokenType.BOOLEAN,
    "BOOL": TokenType.BOOLEAN,
    "LIKE": TokenType.LIKE,
}


class TokenizerError(Exception):
    """Error during tokenization."""
    def __init__(self, message: str, line: int, column: int):
        self.line = line
        self.column = column
        super().__init__(f"Line {line}, Column {column}: {message}")


class Tokenizer:
    """SQL Tokenizer - converts SQL string to tokens."""
    
    def __init__(self, sql: str):
        self.sql = sql
        self.pos = 0
        self.line = 1
        self.column = 1
    
    def tokenize(self) -> list[Token]:
        """Tokenize the entire SQL string."""
        tokens = []
        for token in self._token_generator():
            tokens.append(token)
            if token.type == TokenType.EOF:
                break
        return tokens
    
    def _token_generator(self) -> Iterator[Token]:
        """Generate tokens one at a time."""
        while self.pos < len(self.sql):
            # Skip whitespace
            if self._current().isspace():
                if self._current() == '\n':
                    self.line += 1
                    self.column = 1
                else:
                    self.column += 1
                self.pos += 1
                continue
            
            # Skip comments
            if self._current() == '-' and self._peek() == '-':
                self._skip_line_comment()
                continue
            
            # Get next token
            token = self._next_token()
            if token:
                yield token
        
        yield Token(TokenType.EOF, "", self.line, self.column)
    
    def _current(self) -> str:
        """Get current character."""
        if self.pos >= len(self.sql):
            return ""
        return self.sql[self.pos]
    
    def _peek(self, offset: int = 1) -> str:
        """Peek ahead by offset characters."""
        pos = self.pos + offset
        if pos >= len(self.sql):
            return ""
        return self.sql[pos]
    
    def _advance(self) -> str:
        """Advance position and return current character."""
        char = self._current()
        self.pos += 1
        self.column += 1
        return char
    
    def _skip_line_comment(self) -> None:
        """Skip a -- line comment."""
        while self.pos < len(self.sql) and self._current() != '\n':
            self.pos += 1
        if self._current() == '\n':
            self.pos += 1
            self.line += 1
            self.column = 1
    
    def _next_token(self) -> Optional[Token]:
        """Parse the next token."""
        start_line = self.line
        start_col = self.column
        
        char = self._current()
        
        # String literals
        if char in ('"', "'"):
            return self._read_string(start_line, start_col)
        
        # Numbers
        if char.isdigit() or (char == '.' and self._peek().isdigit()):
            return self._read_number(start_line, start_col)
        
        # Identifiers and keywords
        if char.isalpha() or char == '_':
            return self._read_identifier(start_line, start_col)
        
        # Operators and punctuation
        return self._read_operator(start_line, start_col)
    
    def _read_string(self, line: int, col: int) -> Token:
        """Read a string literal."""
        quote = self._advance()  # Opening quote
        value = ""
        
        while self.pos < len(self.sql):
            char = self._current()
            
            if char == quote:
                self._advance()  # Closing quote
                return Token(TokenType.STRING, value, line, col)
            
            if char == '\\':
                self._advance()
                escaped = self._advance()
                escape_map = {'n': '\n', 't': '\t', 'r': '\r', '\\': '\\', "'": "'", '"': '"'}
                value += escape_map.get(escaped, escaped)
            else:
                if char == '\n':
                    self.line += 1
                    self.column = 0
                value += self._advance()
        
        raise TokenizerError(f"Unterminated string literal", line, col)
    
    def _read_number(self, line: int, col: int) -> Token:
        """Read a numeric literal."""
        value = ""
        has_dot = False
        
        while self.pos < len(self.sql):
            char = self._current()
            
            if char.isdigit():
                value += self._advance()
            elif char == '.' and not has_dot:
                has_dot = True
                value += self._advance()
            else:
                break
        
        return Token(TokenType.NUMBER, value, line, col)
    
    def _read_identifier(self, line: int, col: int) -> Token:
        """Read an identifier or keyword."""
        value = ""
        
        while self.pos < len(self.sql):
            char = self._current()
            
            if char.isalnum() or char == '_':
                value += self._advance()
            else:
                break
        
        # Check if it's a keyword
        upper_value = value.upper()
        if upper_value in KEYWORDS:
            return Token(KEYWORDS[upper_value], value.upper(), line, col)
        
        return Token(TokenType.IDENTIFIER, value, line, col)
    
    def _read_operator(self, line: int, col: int) -> Token:
        """Read an operator or punctuation."""
        char = self._advance()
        
        # Two-character operators
        if char == '!' and self._current() == '=':
            self._advance()
            return Token(TokenType.NOT_EQUALS, "!=", line, col)
        if char == '<':
            if self._current() == '=':
                self._advance()
                return Token(TokenType.LESS_EQUAL, "<=", line, col)
            if self._current() == '>':
                self._advance()
                return Token(TokenType.NOT_EQUALS, "<>", line, col)
            return Token(TokenType.LESS_THAN, "<", line, col)
        if char == '>':
            if self._current() == '=':
                self._advance()
                return Token(TokenType.GREATER_EQUAL, ">=", line, col)
            return Token(TokenType.GREATER_THAN, ">", line, col)
        
        # Single-character tokens
        single_char_tokens = {
            '=': TokenType.EQUALS,
            '+': TokenType.PLUS,
            '-': TokenType.MINUS,
            '*': TokenType.STAR,
            '/': TokenType.SLASH,
            ',': TokenType.COMMA,
            ';': TokenType.SEMICOLON,
            '(': TokenType.LPAREN,
            ')': TokenType.RPAREN,
            '.': TokenType.DOT,
        }
        
        if char in single_char_tokens:
            return Token(single_char_tokens[char], char, line, col)
        
        raise TokenizerError(f"Unexpected character: {char!r}", line, col)


def tokenize(sql: str) -> list[Token]:
    """Convenience function to tokenize SQL."""
    return Tokenizer(sql).tokenize()
