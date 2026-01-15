"""
MiniDB Data Types

Supported SQL data types with Python type mapping and validation.
"""

from enum import Enum
from typing import Any, Union


class DataType(Enum):
    """Supported SQL data types."""
    INTEGER = "INTEGER"
    TEXT = "TEXT"
    REAL = "REAL"
    BOOLEAN = "BOOLEAN"
    
    @classmethod
    def from_string(cls, type_str: str) -> "DataType":
        """Parse data type from SQL string."""
        type_str = type_str.upper().strip()
        
        # Handle aliases
        aliases = {
            "INT": "INTEGER",
            "STRING": "TEXT",
            "VARCHAR": "TEXT",
            "CHAR": "TEXT",
            "FLOAT": "REAL",
            "DOUBLE": "REAL",
            "BOOL": "BOOLEAN",
        }
        
        type_str = aliases.get(type_str, type_str)
        
        try:
            return cls(type_str)
        except ValueError:
            raise ValueError(f"Unknown data type: {type_str}")
    
    def python_type(self) -> type:
        """Get corresponding Python type."""
        mapping = {
            DataType.INTEGER: int,
            DataType.TEXT: str,
            DataType.REAL: float,
            DataType.BOOLEAN: bool,
        }
        return mapping[self]
    
    def validate(self, value: Any) -> bool:
        """Check if value matches this type."""
        if value is None:
            return True  # NULL is valid for any type
        
        if self == DataType.INTEGER:
            return isinstance(value, int) and not isinstance(value, bool)
        elif self == DataType.TEXT:
            return isinstance(value, str)
        elif self == DataType.REAL:
            return isinstance(value, (int, float)) and not isinstance(value, bool)
        elif self == DataType.BOOLEAN:
            return isinstance(value, bool)
        return False
    
    def cast(self, value: Any) -> Any:
        """Cast value to this type."""
        if value is None:
            return None
        
        try:
            if self == DataType.INTEGER:
                return int(value)
            elif self == DataType.TEXT:
                return str(value)
            elif self == DataType.REAL:
                return float(value)
            elif self == DataType.BOOLEAN:
                if isinstance(value, str):
                    return value.upper() in ("TRUE", "1", "YES")
                return bool(value)
        except (ValueError, TypeError):
            raise TypeError(f"Cannot cast {value!r} to {self.value}")
        
        return value


class Column:
    """Represents a table column with name, type, and constraints."""
    
    def __init__(
        self,
        name: str,
        data_type: DataType,
        primary_key: bool = False,
        unique: bool = False,
        nullable: bool = True,
        default: Any = None
    ):
        self.name = name
        self.data_type = data_type
        self.primary_key = primary_key
        self.unique = unique or primary_key  # PK implies unique
        self.nullable = nullable and not primary_key  # PK implies not null
        self.default = default
    
    def validate(self, value: Any) -> tuple[bool, str]:
        """Validate a value for this column. Returns (is_valid, error_message)."""
        # Check NULL constraint
        if value is None:
            if not self.nullable:
                return False, f"Column '{self.name}' cannot be NULL"
            return True, ""
        
        # Check type
        if not self.data_type.validate(value):
            return False, f"Invalid type for column '{self.name}': expected {self.data_type.value}, got {type(value).__name__}"
        
        return True, ""
    
    def to_dict(self) -> dict:
        """Serialize column to dictionary."""
        return {
            "name": self.name,
            "type": self.data_type.value,
            "primary_key": self.primary_key,
            "unique": self.unique,
            "nullable": self.nullable,
            "default": self.default,
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> "Column":
        """Deserialize column from dictionary."""
        return cls(
            name=data["name"],
            data_type=DataType.from_string(data["type"]),
            primary_key=data.get("primary_key", False),
            unique=data.get("unique", False),
            nullable=data.get("nullable", True),
            default=data.get("default"),
        )
    
    def __repr__(self) -> str:
        constraints = []
        if self.primary_key:
            constraints.append("PRIMARY KEY")
        elif self.unique:
            constraints.append("UNIQUE")
        if not self.nullable:
            constraints.append("NOT NULL")
        
        constraint_str = " " + " ".join(constraints) if constraints else ""
        return f"Column({self.name} {self.data_type.value}{constraint_str})"
