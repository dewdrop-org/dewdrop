"""Evaluate a bounded read-only subset of Dew expressions."""

from dataclasses import dataclass
from functools import lru_cache
import math
import operator
import re
import struct
import time


class EvaluationError(ValueError):
    pass


INTS = {"U8": (8, False), "I32": (32, True), "U32": (32, False),
        "I64": (64, True), "U64": (64, False)}
FLOATS = {"F32", "F64"}
CASTS = INTS.keys() | FLOATS
TOKEN = re.compile(
    r"\s*(?:(0[xX][0-9a-fA-F_]+|0[bB][01_]+|\d[\d_]*(?:\.[\d_]+)?(?:[eE][+-]?[\d_]+)?)([ui](?:8|32|64)|f(?:32|64))?"
    r"|([^\W\d]\w*)|(\|\||&&|<<|>>|==|!=|<=|>=|\*\*|[.\[\]() +*/%<>!|^&-]))"
)
PRECEDENCE = {symbol: level for level, group in enumerate((
    ("||",), ("&&",), ("|",), ("^",), ("&",), ("==", "!="), ("<", "<=", ">", ">="),
    ("<<", ">>"), ("+", "-"), ("*", "/", "%"), ("**",),
), 1) for symbol in group}
COMPARISONS = {"==": operator.eq, "!=": operator.ne, "<": operator.lt,
               "<=": operator.le, ">": operator.gt, ">=": operator.ge}


@dataclass(frozen=True)
class Value:
    kind: str
    data: object
    field: object = None
    index: object = None
    count: int = 0
    names: tuple = ()
    page: object = None


def integer(kind, data):
    width, signed = INTS[kind]
    bits = data & ((1 << width) - 1)
    if signed and bits >= 1 << (width - 1):
        bits -= 1 << width
    return Value(kind, bits)


def floating(kind, data):
    if kind == "F32":
        try:
            data = struct.unpack("<f", struct.pack("<f", data))[0]
        except OverflowError:
            data = math.copysign(math.inf, data)
    return Value(kind, data)


def text(value):
    if value.kind == "Bool":
        return "true" if value.data else "false"
    if value.kind == "Unit":
        return "()"
    return str(value.data)


class Parser:
    def __init__(self, source):
        self.tokens = []
        position = 0
        while position < len(source):
            match = TOKEN.match(source, position)
            if match is None:
                raise EvaluationError(f"unsupported character at offset {position + 1}")
            number, suffix, name, symbol = match.groups()
            self.tokens.append(("literal", number, suffix) if number is not None else
                               ("name", name) if name is not None else (symbol,))
            position = match.end()
            if len(self.tokens) > 256:
                raise EvaluationError("too many tokens in Dew expression")
        self.tokens.append(("end",))
        self.position = 0

    def peek(self):
        return self.tokens[self.position][0]

    def take(self):
        token = self.tokens[self.position]
        self.position += 1
        return token

    def require(self, symbol):
        if self.peek() != symbol:
            raise EvaluationError(f"expected {symbol!r}")
        self.take()

    def term(self, minimum=1, depth=0):
        if depth > 32:
            raise EvaluationError("Dew expression exceeds the nesting limit")
        token = self.take()
        operation = token[0]
        if operation in ("-", "+", "!"):
            lhs = ("unary", operation, self.term(12, depth + 1))
        elif operation == "(":
            lhs = self.term(1, depth + 1)
            self.require(")")
        elif operation == "literal":
            lhs = token
        elif operation == "name":
            if self.peek() == "(":
                name = token[1].upper()
                if name not in CASTS:
                    raise EvaluationError("target function calls are unsupported")
                self.take()
                lhs = ("cast", name, self.term(1, depth + 1))
                self.require(")")
            else:
                lhs = token
        else:
            raise EvaluationError("expected a Dew value")
        while True:
            symbol = self.peek()
            if symbol == ".":
                self.take()
                member = self.take()
                if member[0] == "name" or member[0] == "literal" and member[1].isdigit() and member[2] is None:
                    lhs = ("field", lhs, member[1])
                elif (member[0] == "literal" and member[2] is None and "." in member[1]
                      and all(part.isdigit() for part in member[1].split("."))):
                    for part in member[1].split("."):
                        lhs = ("field", lhs, part)
                else:
                    raise EvaluationError("expected a Dew field name")
            elif symbol == "[":
                self.take()
                lhs = ("index", lhs, self.term(1, depth + 1))
                self.require("]")
            elif symbol == "(":
                raise EvaluationError("target function calls are unsupported")
            else:
                precedence = PRECEDENCE.get(symbol, 0)
                if precedence < minimum:
                    return lhs
                if symbol in COMPARISONS and lhs[0] == "binary" and lhs[1] in COMPARISONS:
                    raise EvaluationError("Dew comparisons cannot be chained")
                self.take()
                rhs = self.term(precedence + (symbol != "**"), depth + 1)
                if symbol in COMPARISONS and rhs[0] == "binary" and rhs[1] in COMPARISONS:
                    raise EvaluationError("Dew comparisons cannot be chained")
                lhs = ("binary", symbol, lhs, rhs)


@lru_cache(maxsize=256)
def parse(source):
    if not isinstance(source, str) or not 0 < len(source) <= 4096 or not source.strip():
        raise EvaluationError("Dew expression is empty or exceeds the length limit")
    parser = Parser(source.strip())
    expression = parser.term()
    parser.require("end")
    return expression


def literal(number, suffix):
    number = number.replace("_", "")
    kind = suffix.upper() if suffix else ""
    prefixed = number[:2].lower() in ("0x", "0b")
    if not prefixed and (kind in FLOATS or any(mark in number.lower() for mark in (".", "e"))):
        if kind in INTS:
            raise EvaluationError("invalid Dew numeric suffix")
        return floating(kind or "F64", float(number))
    try:
        value = int(number, 0 if prefixed else 10)
    except ValueError as error:
        raise EvaluationError("invalid Dew integer literal") from error
    if kind and kind not in INTS:
        raise EvaluationError("invalid Dew numeric suffix")
    if value >= 1 << (INTS[kind][0] if kind else 64):
        raise EvaluationError("Dew integer literal exceeds its width")
    return integer(kind, value) if kind else Value("literal", value)


def convert(value, kind):
    if value.kind not in CASTS and value.kind != "literal":
        raise EvaluationError("numeric conversion requires a Dew scalar")
    if kind not in CASTS:
        raise EvaluationError("numeric conversion requires a Dew scalar")
    if kind in FLOATS:
        return floating(kind, float(value.data))
    if value.kind in FLOATS:
        width, signed = INTS[kind]
        lower = -(1 << (width - 1)) if signed else 0
        upper = 1 << (width - 1 if signed else width)
        if not math.isfinite(value.data) or not lower <= value.data < upper:
            raise EvaluationError("Dew numeric conversion is out of bounds")
    return integer(kind, int(value.data))


def binary(symbol, left, right):
    if left.kind == "literal" or right.kind == "literal":
        kind = right.kind if left.kind == "literal" else left.kind
        if kind == "literal":
            lo = min(left.data, right.data)
            hi = max(left.data, right.data)
            if -(1 << 31) <= lo and hi < (1 << 31):
                kind = "I32"
            elif -(1 << 63) <= lo and hi < (1 << 63):
                kind = "I64"
            else:
                kind = "U64"
        if kind not in CASTS:
            raise EvaluationError("Dew operands have different types")
        if left.kind == "literal":
            left = convert(left, kind)
        if right.kind == "literal":
            right = convert(right, kind)
    if left.kind != right.kind:
        raise EvaluationError("Dew operands have different types")
    kind, a, b = left.kind, left.data, right.data
    if symbol in COMPARISONS:
        if kind not in CASTS and not (kind == "Bool" and symbol in ("==", "!=")):
            raise EvaluationError("comparison requires Dew scalar operands")
        return Value("Bool", bool(COMPARISONS[symbol](a, b)))
    if kind in FLOATS:
        if symbol == "/" and b == 0:
            if a == 0 or math.isnan(a):
                return Value(kind, math.nan)
            return Value(kind, math.copysign(math.inf, math.copysign(1, a) * math.copysign(1, b)))
        operations = {"+": operator.add, "-": operator.sub, "*": operator.mul, "/": operator.truediv}
        if symbol not in operations:
            raise EvaluationError("operator requires Dew integer operands")
        return floating(kind, operations[symbol](a, b))
    if kind not in INTS:
        raise EvaluationError("operator requires Dew numeric operands")
    width, signed = INTS[kind]
    if symbol in ("/", "%"):
        if not b:
            raise EvaluationError("division by zero")
        if signed and a == -(1 << (width - 1)) and b == -1:
            if symbol == "/":
                raise EvaluationError("signed division overflow")
            return integer(kind, 0)
        quotient = abs(a) // abs(b)
        if (a < 0) != (b < 0):
            quotient = -quotient
        return integer(kind, quotient if symbol == "/" else a - quotient * b)
    if symbol == "**":
        if b < 0:
            raise EvaluationError("negative integer exponent")
        return integer(kind, pow(a, b, 1 << width))
    if symbol in ("<<", ">>"):
        return integer(kind, (a << (b & (width - 1))) if symbol == "<<" else (a >> (b & (width - 1))))
    operations = {"+": operator.add, "-": operator.sub, "*": operator.mul,
                  "&": operator.and_, "|": operator.or_, "^": operator.xor}
    return integer(kind, operations[symbol](a, b))


def evaluate(source, resolve):
    tree = parse(source)
    deadline = time.monotonic() + 0.5
    remaining = 512

    def visit(node):
        nonlocal remaining
        remaining -= 1
        if remaining < 0 or time.monotonic() > deadline:
            raise EvaluationError("Dew evaluation limit exceeded")
        op, *args = node
        if op == "name":
            name, = args
            return Value("Bool", name == "true") if name in ("true", "false") else resolve(name)
        if op == "literal":
            return literal(*args)
        if op == "cast":
            kind, argument = args
            return convert(visit(argument), kind)
        if op == "field":
            item, name = args
            value = visit(item)
            if value.field is None:
                raise EvaluationError("Dew value has no inspectable fields")
            return value.field(name)
        if op == "index":
            item, subscript = args
            value, index = visit(item), visit(subscript)
            if value.index is None or index.kind not in INTS and index.kind != "literal":
                raise EvaluationError("indexing requires a Dew array and integer index")
            if not 0 <= index.data < value.count:
                raise EvaluationError("Dew array index is out of bounds")
            return value.index(index.data)
        if op == "unary":
            symbol, item = args
            value = visit(item)
            if symbol == "!":
                if value.kind != "Bool":
                    raise EvaluationError("Dew Boolean operator requires Bool")
                return Value("Bool", not value.data)
            if value.kind in INTS:
                return integer(value.kind, -value.data if symbol == "-" else value.data)
            if value.kind in FLOATS or value.kind == "literal":
                return Value(value.kind, -value.data if symbol == "-" else value.data)
            raise EvaluationError("Dew unary operator requires a number")
        symbol, left, right = args
        lhs = visit(left)
        if symbol in ("&&", "||"):
            if lhs.kind != "Bool":
                raise EvaluationError("Dew Boolean operator requires Bool")
            if lhs.data == (symbol == "||"):
                return lhs
            rhs = visit(right)
            if rhs.kind != "Bool":
                raise EvaluationError("Dew Boolean operator requires Bool")
            return rhs
        return binary(symbol, lhs, visit(right))

    result = visit(tree)
    if time.monotonic() > deadline:
        raise EvaluationError("Dew evaluation limit exceeded")
    return result
