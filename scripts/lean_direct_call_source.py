"""Propose Lean terms for the canonical freestanding U32 direct-call grammar."""

import json
import re


IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
LITERAL = re.compile(r"[0-9]+u32")
TOKEN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*|[0-9]+u32|->|[(){},:+*;\-]")
OPERATORS = {"+": (1, "add"), "-": (1, "sub"), "*": (2, "mul")}


def tokenize(source: bytes) -> list[str]:
    text = source.decode("ascii")
    tokens = []
    end = 0
    for match in TOKEN.finditer(text):
        if text[end:match.start()].strip():
            raise ValueError(f"unsupported source spelling at byte {end}")
        tokens.append(match.group())
        end = match.end()
    if text[end:].strip():
        raise ValueError(f"unsupported source spelling at byte {end}")
    return tokens


class Parser:
    def __init__(self, source: bytes):
        self.tokens = tokenize(source)
        self.index = 0
        self.targets: dict[str, tuple[int, int]] = {}

    def peek(self) -> str:
        return self.tokens[self.index] if self.index < len(self.tokens) else ""

    def take(self) -> str:
        token = self.peek()
        if not token:
            raise ValueError("unexpected end of Dew source")
        self.index += 1
        return token

    def accept(self, token: str) -> bool:
        if self.peek() == token:
            self.index += 1
            return True
        return False

    def expect(self, token: str) -> None:
        seen = self.take()
        if seen != token:
            raise ValueError(f"expected {token!r}, found {seen!r}")

    def identifier(self) -> str:
        token = self.take()
        if not IDENTIFIER.fullmatch(token):
            raise ValueError(f"expected an identifier, found {token!r}")
        return token

    def expression(self, parameters: dict[str, int], minimum: int = 1) -> str:
        left = self.atom(parameters)
        while (operator := OPERATORS.get(self.peek())) is not None and operator[0] >= minimum:
            self.take()
            precedence, name = operator
            right = self.expression(parameters, precedence + 1)
            left = f"(.binary .{name} {left} {right})"
        return left

    def atom(self, parameters: dict[str, int]) -> str:
        if self.accept("("):
            expression = self.expression(parameters)
            self.expect(")")
            return expression
        token = self.take()
        if LITERAL.fullmatch(token):
            value = int(token[:-3])
            if value >= 2**32:
                raise ValueError(f"U32 literal out of range: {token}")
            return f"(.literal {value})"
        if not IDENTIFIER.fullmatch(token):
            raise ValueError(f"expected a U32 expression, found {token!r}")
        if self.accept("("):
            if token in parameters:
                raise ValueError(f"parameter shadows direct call target: {token}")
            if token not in self.targets:
                raise ValueError(f"direct call target must be an earlier declaration: {token}")
            target, arity = self.targets[token]
            arguments = []
            if not self.accept(")"):
                arguments.append(self.expression(parameters))
                while self.accept(","):
                    arguments.append(self.expression(parameters))
                self.expect(")")
            if len(arguments) != arity:
                raise ValueError(f"{token} expects {arity} arguments, found {len(arguments)}")
            return f"(.call {target} [{', '.join(arguments)}])"
        if token not in parameters:
            raise ValueError(f"unknown U32 parameter: {token}")
        return f"(.arg {parameters[token]})"

    def declaration(self) -> tuple[str, bool, int, str]:
        exported = self.accept("export")
        self.expect("fn")
        name = self.identifier()
        if name in self.targets:
            raise ValueError(f"duplicate function: {name}")
        self.expect("(")
        parameters = {}
        if not self.accept(")"):
            while True:
                parameter = self.identifier()
                if parameter in parameters or len(parameters) == 32:
                    raise ValueError(f"invalid parameter list for {name}")
                self.expect(":")
                self.expect("U32")
                parameters[parameter] = len(parameters)
                if not self.accept(","):
                    break
            self.expect(")")
        self.expect("->")
        self.expect("U32")
        self.expect("{")
        expression = self.expression(parameters)
        self.expect("}")
        self.targets[name] = (len(self.targets), len(parameters))
        return name, exported, len(parameters), expression


def candidate_terms(source: bytes) -> tuple[str, list[str]]:
    """Return an untrusted typed candidate and the proposed public names."""
    parser = Parser(source)
    parser.expect("freestanding")
    parser.expect(";")
    bodies, declarations, exports = [], [], []
    while parser.peek():
        name, exported, arity, expression = parser.declaration()
        index = len(declarations)
        bodies.append(f"private def sourceBody{index} : DirectCallSource.Expr {arity} := {expression}")
        visibility = "true" if exported else "false"
        declarations.append(f"⟨{json.dumps(name)}, {visibility}, {arity}, sourceBody{index}⟩")
        if exported:
            exports.append(name)
    functions = ",\n  ".join(declarations)
    return "\n".join(bodies + [f"private def program : DirectCallSource.Module := [\n  {functions}]\n"]), exports
