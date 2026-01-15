"""
MiniDB SQL Parser

Parses SQL tokens into Abstract Syntax Trees (AST) for execution.
"""

from dataclasses import dataclass, field
from typing import Any, Optional, Union
from .tokenizer import Token, TokenType, Tokenizer


class ParseError(Exception):
    """Error during SQL parsing."""
    def __init__(self, message: str, token: Optional[Token] = None):
        self.token = token
        if token:
            super().__init__(f"Line {token.line}, Column {token.column}: {message}")
        else:
            super().__init__(message)


# AST Node Types
@dataclass
class ColumnDef:
    """Column definition in CREATE TABLE."""
    name: str
    data_type: str
    primary_key: bool = False
    unique: bool = False
    nullable: bool = True


@dataclass
class CreateTableStmt:
    """CREATE TABLE statement."""
    table_name: str
    columns: list[ColumnDef]


@dataclass
class DropTableStmt:
    """DROP TABLE statement."""
    table_name: str


@dataclass
class InsertStmt:
    """INSERT statement."""
    table_name: str
    columns: Optional[list[str]]
    values: list[Any]


@dataclass
class ColumnRef:
    """Reference to a column, optionally with table alias."""
    name: str
    table: Optional[str] = None


@dataclass
class BinaryOp:
    """Binary operation (e.g., a = b, x > 5)."""
    left: Any
    operator: str
    right: Any


@dataclass
class SelectStmt:
    """SELECT statement."""
    columns: list[Union[str, ColumnRef]]  # ["*"] or list of column names
    table_name: str
    table_alias: Optional[str] = None
    where: Optional[BinaryOp] = None
    joins: list["JoinClause"] = field(default_factory=list)
    order_by: Optional[list[tuple[str, str]]] = None  # [(col, ASC/DESC)]
    limit: Optional[int] = None
    offset: Optional[int] = None


@dataclass
class JoinClause:
    """JOIN clause."""
    table_name: str
    table_alias: Optional[str]
    condition: BinaryOp
    join_type: str = "INNER"


@dataclass
class UpdateStmt:
    """UPDATE statement."""
    table_name: str
    updates: dict[str, Any]
    where: Optional[BinaryOp] = None


@dataclass
class DeleteStmt:
    """DELETE statement."""
    table_name: str
    where: Optional[BinaryOp] = None


class Parser:
    """SQL Parser - converts tokens to AST."""
    
    def __init__(self, tokens: list[Token]):
        self.tokens = tokens
        self.pos = 0
    
    @classmethod
    def parse_sql(cls, sql: str) -> Any:
        """Parse SQL string to AST."""
        tokenizer = Tokenizer(sql)
        tokens = tokenizer.tokenize()
        parser = cls(tokens)
        return parser.parse()
    
    def parse(self) -> Any:
        """Parse tokens into AST."""
        stmt = self._parse_statement()
        
        # Consume optional semicolon
        if self._check(TokenType.SEMICOLON):
            self._advance()
        
        return stmt
    
    def _current(self) -> Token:
        """Get current token."""
        if self.pos >= len(self.tokens):
            return self.tokens[-1]  # Return EOF
        return self.tokens[self.pos]
    
    def _peek(self, offset: int = 1) -> Token:
        """Peek ahead by offset tokens."""
        pos = self.pos + offset
        if pos >= len(self.tokens):
            return self.tokens[-1]
        return self.tokens[pos]
    
    def _advance(self) -> Token:
        """Advance to next token and return current."""
        token = self._current()
        self.pos += 1
        return token
    
    def _check(self, *types: TokenType) -> bool:
        """Check if current token is one of the given types."""
        return self._current().type in types
    
    def _match(self, *types: TokenType) -> Optional[Token]:
        """If current token matches, advance and return it."""
        if self._check(*types):
            return self._advance()
        return None
    
    def _expect(self, token_type: TokenType, message: str) -> Token:
        """Expect a specific token type or raise error."""
        if self._check(token_type):
            return self._advance()
        raise ParseError(f"{message}, got {self._current().type.name}", self._current())
    
    def _parse_statement(self) -> Any:
        """Parse a SQL statement."""
        if self._check(TokenType.SELECT):
            return self._parse_select()
        elif self._check(TokenType.INSERT):
            return self._parse_insert()
        elif self._check(TokenType.UPDATE):
            return self._parse_update()
        elif self._check(TokenType.DELETE):
            return self._parse_delete()
        elif self._check(TokenType.CREATE):
            return self._parse_create()
        elif self._check(TokenType.DROP):
            return self._parse_drop()
        else:
            raise ParseError(f"Unexpected token: {self._current().value}", self._current())
    
    def _parse_create(self) -> CreateTableStmt:
        """Parse CREATE TABLE statement."""
        self._expect(TokenType.CREATE, "Expected CREATE")
        self._expect(TokenType.TABLE, "Expected TABLE")
        
        table_name = self._expect(TokenType.IDENTIFIER, "Expected table name").value
        
        self._expect(TokenType.LPAREN, "Expected '('")
        
        columns = []
        while True:
            col_def = self._parse_column_def()
            columns.append(col_def)
            
            if self._check(TokenType.RPAREN):
                break
            
            self._expect(TokenType.COMMA, "Expected ',' or ')'")
        
        self._expect(TokenType.RPAREN, "Expected ')'")
        
        return CreateTableStmt(table_name, columns)
    
    def _parse_column_def(self) -> ColumnDef:
        """Parse a column definition."""
        name = self._expect(TokenType.IDENTIFIER, "Expected column name").value
        
        # Data type
        type_token = self._advance()
        if type_token.type not in (TokenType.INTEGER, TokenType.TEXT, TokenType.REAL, TokenType.BOOLEAN, TokenType.IDENTIFIER):
            raise ParseError(f"Expected data type, got {type_token.value}", type_token)
        data_type = type_token.value.upper()
        
        primary_key = False
        unique = False
        nullable = True
        
        # Parse constraints
        while True:
            if self._match(TokenType.PRIMARY):
                self._expect(TokenType.KEY, "Expected KEY after PRIMARY")
                primary_key = True
                nullable = False
            elif self._match(TokenType.UNIQUE):
                unique = True
            elif self._match(TokenType.NOT):
                self._expect(TokenType.NULL, "Expected NULL after NOT")
                nullable = False
            else:
                break
        
        return ColumnDef(name, data_type, primary_key, unique, nullable)
    
    def _parse_drop(self) -> DropTableStmt:
        """Parse DROP TABLE statement."""
        self._expect(TokenType.DROP, "Expected DROP")
        self._expect(TokenType.TABLE, "Expected TABLE")
        table_name = self._expect(TokenType.IDENTIFIER, "Expected table name").value
        return DropTableStmt(table_name)
    
    def _parse_insert(self) -> InsertStmt:
        """Parse INSERT statement."""
        self._expect(TokenType.INSERT, "Expected INSERT")
        self._expect(TokenType.INTO, "Expected INTO")
        
        table_name = self._expect(TokenType.IDENTIFIER, "Expected table name").value
        
        # Optional column list
        columns = None
        if self._check(TokenType.LPAREN):
            self._advance()
            columns = []
            while True:
                col_name = self._expect(TokenType.IDENTIFIER, "Expected column name").value
                columns.append(col_name)
                if not self._match(TokenType.COMMA):
                    break
            self._expect(TokenType.RPAREN, "Expected ')'")
        
        self._expect(TokenType.VALUES, "Expected VALUES")
        self._expect(TokenType.LPAREN, "Expected '('")
        
        values = []
        while True:
            value = self._parse_value()
            values.append(value)
            if not self._match(TokenType.COMMA):
                break
        
        self._expect(TokenType.RPAREN, "Expected ')'")
        
        return InsertStmt(table_name, columns, values)
    
    def _parse_value(self) -> Any:
        """Parse a literal value."""
        token = self._current()
        
        if token.type == TokenType.NUMBER:
            self._advance()
            if '.' in token.value:
                return float(token.value)
            return int(token.value)
        elif token.type == TokenType.STRING:
            self._advance()
            return token.value
        elif token.type == TokenType.TRUE:
            self._advance()
            return True
        elif token.type == TokenType.FALSE:
            self._advance()
            return False
        elif token.type == TokenType.NULL:
            self._advance()
            return None
        else:
            raise ParseError(f"Expected value, got {token.value}", token)
    
    def _parse_select(self) -> SelectStmt:
        """Parse SELECT statement."""
        self._expect(TokenType.SELECT, "Expected SELECT")
        
        # Parse column list
        columns = []
        if self._match(TokenType.STAR):
            columns = ["*"]
        else:
            while True:
                col_ref = self._parse_column_ref()
                columns.append(col_ref)
                if not self._match(TokenType.COMMA):
                    break
        
        self._expect(TokenType.FROM, "Expected FROM")
        
        table_name = self._expect(TokenType.IDENTIFIER, "Expected table name").value
        table_alias = None
        
        # Optional alias
        if self._match(TokenType.AS):
            table_alias = self._expect(TokenType.IDENTIFIER, "Expected alias").value
        elif self._check(TokenType.IDENTIFIER) and not self._check(TokenType.WHERE, TokenType.JOIN, TokenType.INNER, TokenType.LEFT, TokenType.RIGHT, TokenType.ORDER, TokenType.LIMIT):
            table_alias = self._advance().value
        
        # Parse JOINs
        joins = []
        while self._check(TokenType.JOIN, TokenType.INNER, TokenType.LEFT, TokenType.RIGHT):
            join_clause = self._parse_join()
            joins.append(join_clause)
        
        # Parse WHERE
        where = None
        if self._match(TokenType.WHERE):
            where = self._parse_condition()
        
        # Parse ORDER BY
        order_by = None
        if self._match(TokenType.ORDER):
            self._expect(TokenType.BY, "Expected BY after ORDER")
            order_by = []
            while True:
                col = self._expect(TokenType.IDENTIFIER, "Expected column name").value
                direction = "ASC"
                if self._match(TokenType.DESC):
                    direction = "DESC"
                elif self._match(TokenType.ASC):
                    direction = "ASC"
                order_by.append((col, direction))
                if not self._match(TokenType.COMMA):
                    break
        
        # Parse LIMIT
        limit = None
        if self._match(TokenType.LIMIT):
            limit_token = self._expect(TokenType.NUMBER, "Expected number after LIMIT")
            limit = int(limit_token.value)
        
        # Parse OFFSET
        offset = None
        if self._match(TokenType.OFFSET):
            offset_token = self._expect(TokenType.NUMBER, "Expected number after OFFSET")
            offset = int(offset_token.value)
        
        return SelectStmt(columns, table_name, table_alias, where, joins, order_by, limit, offset)
    
    def _parse_column_ref(self) -> Union[str, ColumnRef]:
        """Parse a column reference (optionally with table prefix)."""
        name = self._expect(TokenType.IDENTIFIER, "Expected column name").value
        
        if self._match(TokenType.DOT):
            col_name = self._expect(TokenType.IDENTIFIER, "Expected column name").value
            return ColumnRef(col_name, name)
        
        return name
    
    def _parse_join(self) -> JoinClause:
        """Parse a JOIN clause."""
        join_type = "INNER"
        
        if self._match(TokenType.LEFT):
            join_type = "LEFT"
        elif self._match(TokenType.RIGHT):
            join_type = "RIGHT"
        elif self._match(TokenType.INNER):
            join_type = "INNER"
        
        self._expect(TokenType.JOIN, "Expected JOIN")
        
        table_name = self._expect(TokenType.IDENTIFIER, "Expected table name").value
        table_alias = None
        
        if self._match(TokenType.AS):
            table_alias = self._expect(TokenType.IDENTIFIER, "Expected alias").value
        elif self._check(TokenType.IDENTIFIER) and not self._check(TokenType.ON):
            table_alias = self._advance().value
        
        self._expect(TokenType.ON, "Expected ON")
        condition = self._parse_condition()
        
        return JoinClause(table_name, table_alias, condition, join_type)
    
    def _parse_condition(self) -> BinaryOp:
        """Parse a WHERE/ON condition."""
        left = self._parse_comparison()
        
        while self._check(TokenType.AND, TokenType.OR):
            op_token = self._advance()
            right = self._parse_comparison()
            left = BinaryOp(left, op_token.value, right)
        
        return left
    
    def _parse_comparison(self) -> BinaryOp:
        """Parse a comparison expression."""
        left = self._parse_expr()
        
        if self._check(TokenType.EQUALS, TokenType.NOT_EQUALS, TokenType.LESS_THAN, 
                       TokenType.GREATER_THAN, TokenType.LESS_EQUAL, TokenType.GREATER_EQUAL, TokenType.LIKE):
            op_token = self._advance()
            right = self._parse_expr()
            return BinaryOp(left, op_token.value, right)
        
        return left
    
    def _parse_expr(self) -> Any:
        """Parse an expression (column ref or value)."""
        token = self._current()
        
        if token.type == TokenType.IDENTIFIER:
            name = self._advance().value
            if self._match(TokenType.DOT):
                col_name = self._expect(TokenType.IDENTIFIER, "Expected column name").value
                return ColumnRef(col_name, name)
            return ColumnRef(name)
        else:
            return self._parse_value()
    
    def _parse_update(self) -> UpdateStmt:
        """Parse UPDATE statement."""
        self._expect(TokenType.UPDATE, "Expected UPDATE")
        
        table_name = self._expect(TokenType.IDENTIFIER, "Expected table name").value
        
        self._expect(TokenType.SET, "Expected SET")
        
        updates = {}
        while True:
            col_name = self._expect(TokenType.IDENTIFIER, "Expected column name").value
            self._expect(TokenType.EQUALS, "Expected '='")
            value = self._parse_value()
            updates[col_name] = value
            if not self._match(TokenType.COMMA):
                break
        
        where = None
        if self._match(TokenType.WHERE):
            where = self._parse_condition()
        
        return UpdateStmt(table_name, updates, where)
    
    def _parse_delete(self) -> DeleteStmt:
        """Parse DELETE statement."""
        self._expect(TokenType.DELETE, "Expected DELETE")
        self._expect(TokenType.FROM, "Expected FROM")
        
        table_name = self._expect(TokenType.IDENTIFIER, "Expected table name").value
        
        where = None
        if self._match(TokenType.WHERE):
            where = self._parse_condition()
        
        return DeleteStmt(table_name, where)


def parse(sql: str) -> Any:
    """Convenience function to parse SQL."""
    return Parser.parse_sql(sql)
