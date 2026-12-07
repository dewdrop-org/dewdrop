"""Build untrusted Lean control-tape candidates from scalar IR v1 reports."""

from collections.abc import Iterable
from dataclasses import dataclass
import json
import re


_NAME = r"[A-Za-z_][A-Za-z_0-9]*"
_NAT = r"(?:0|[1-9][0-9]*)"
_VALUE = rf"\$({_NAT})"
_BLOCK = rf"block-({_NAT})"
_STAGES = {"as-lifted": "as-lifted optimizer passes disabled", "pre-lowering": "pre-lowering"}
_GUARDS = {"guard.zero": "guardZero", "guard.true": "guardTrue"}
_ZERO_COMPARISONS = {"u32.cmp.eqz", "bool.cmp.eqz"}
_SPECIAL_ARITIES = dict.fromkeys(_ZERO_COMPARISONS, 1) | {"select": 3}
_BINARY = {
    "u32.add": "add", "u32.sub": "sub", "u32.mul": "mul",
    "u32.div_u": "divU", "u32.rem_u": "remU", "u32.and": "and",
    "u32.or": "or", "u32.xor": "xor", "u32.shl": "shl", "u32.shr_u": "shrU",
    "u32.cmp.eq": "eq", "u32.cmp.ne": "ne", "u32.cmp.lt_u": "ltU",
    "u32.cmp.le_u": "leU", "u32.cmp.gt_u": "gtU", "u32.cmp.ge_u": "geU",
    "bool.cmp.eq": "eq", "bool.cmp.ne": "ne",
}
_TRAPS = {
    "division_by_zero": 0,
    "division_overflow": 1,
    "null_dereference": 2,
    "index_out_of_bounds": 3,
    "assertion_failed": 4,
}


@dataclass(frozen=True)
class Instruction:
    dst: int | None
    opcode: str
    operands: tuple[int | bool, ...]


@dataclass(frozen=True)
class Edge:
    target: int
    args: tuple[int, ...] = ()


@dataclass(frozen=True)
class Terminator:
    opcode: str
    row: int
    value: int | None = None
    edges: tuple[Edge, ...] = ()


@dataclass(frozen=True)
class Block:
    id: int
    params: tuple[int, ...]
    body: tuple[Instruction, ...]
    terminator: Terminator


@dataclass(frozen=True)
class Export:
    name: str
    index: int
    blocks: tuple[Block, ...]


def _match(pattern: str, value: str) -> re.Match[str]:
    matched = re.fullmatch(pattern, value)
    if matched is None:
        raise ValueError(f"unsupported scalar control report text: {value!r}")
    return matched


def _number(token: str) -> int:
    return int(_match(_NAT, token)[0])


def _value(token: str) -> int:
    return int(_match(_VALUE, token)[1])


def _target(token: str) -> int:
    return int(_match(_BLOCK, token)[1])


def _instruction(line: str) -> Instruction:
    label, separator, expression = _match(r"  (.+)", line)[1].partition(" = ")
    if not separator:
        opcode, argument = label.split(" ", 1)
        if opcode in _GUARDS:
            return Instruction(None, opcode, (_value(argument),))
        raise ValueError(f"unsupported scalar control operation: {line!r}")

    dst = _value(label)
    opcode, arguments = expression.split(" ", 1)
    if opcode == "param":
        return Instruction(dst, opcode, (_number(arguments),))
    if opcode == "u32.const":
        word = _number(arguments)
        if word >= 2**32:
            raise ValueError(f"constant is outside U32: {word}")
        return Instruction(dst, opcode, (word,))
    if opcode == "bool.const":
        return Instruction(dst, opcode, (_match(r"true|false", arguments)[0] == "true",))

    values = tuple(map(_value, arguments.split(", ")))
    expected_arity = 2 if opcode in _BINARY else _SPECIAL_ARITIES.get(opcode)
    if len(values) != expected_arity:
        raise ValueError(f"unsupported scalar control operation: {line!r}")
    return Instruction(dst, opcode, values)


def _terminator(line: str) -> Terminator:
    match = _match(rf"  (jump|branch|return|trap) (.+) ;; {_VALUE}", line)
    opcode, arguments, row_text = match.groups()
    row = int(row_text)
    if opcode == "return":
        return Terminator(opcode, row, _value(arguments))
    if opcode == "trap":
        if arguments not in _TRAPS:
            raise ValueError(f"unsupported scalar control trap: {arguments!r}")
        return Terminator(opcode, row, _TRAPS[arguments])
    if opcode == "jump":
        target, *values = arguments.split(", ")
        return Terminator(opcode, row, edges=(Edge(_target(target), tuple(map(_value, values))),))
    condition, yes, no = arguments.split(", ")
    return Terminator(opcode, row, _value(condition), (Edge(_target(yes)), Edge(_target(no))))


def _block(chunk: str) -> Block:
    header, *rows = chunk.split("\n")
    match = _match(rf"{_BLOCK}:(?: \(([^()]+)\))?", header)
    id_text, parameters = match.groups()
    params = tuple(map(_value, parameters.split(", "))) if parameters else ()
    if not rows:
        raise ValueError(f"control block has no terminator: {header!r}")
    return Block(int(id_text), params, tuple(map(_instruction, rows[:-1])), _terminator(rows[-1]))


def parse_report(report: bytes, *, stage: str = "as-lifted") -> list[Export]:
    """Read the modeled envelope, blocks, instructions, and edge operands."""
    if stage not in _STAGES:
        raise ValueError(f"unsupported control report stage: {stage!r}")
    if not report.endswith(b"\n"):
        raise ValueError("control report must end in a line feed")
    header, export_table, counts, *functions = report[:-1].decode("ascii").split("\n\n")
    _match(rf";; Dewdrop IR v1 module-fnv1a64 [0-9a-f]{{16}} stage {re.escape(_STAGES[stage])}\nimports", header)
    table, *export_lines = export_table.split("\n")
    _match("exports", table)
    defined = int(_match(rf";; Functions: 0 imported, ({_NAT}) defined", counts)[1])
    bindings = [_match(rf'  export "({_NAME})" func ({_NAT})', line).groups() for line in export_lines]

    entries: list[Export] = []
    function_name = ""
    blocks: list[Block] = []

    def finish_function():
        if len(entries) >= len(bindings) or not blocks:
            raise ValueError(f"missing export or graph for function {function_name!r}")
        name, index = bindings[len(entries)]
        if name != function_name:
            raise ValueError(f"function {function_name!r} does not match export {name!r}")
        entries.append(Export(name, int(index), tuple(blocks)))

    for chunk in functions:
        if chunk.startswith("func "):
            if function_name:
                finish_function()
            function_name = _match(rf"func ({_NAME}):", chunk)[1]
            blocks.clear()
        else:
            if not function_name:
                raise ValueError("control block precedes its function header")
            blocks.append(_block(chunk))
    if function_name:
        finish_function()
    if not entries or len(entries) != defined or len(entries) != len(bindings):
        raise ValueError("control report requires matching nonempty function and export lists")
    return entries


def _lean_list(items: Iterable[int | str]) -> str:
    return "[" + ", ".join(map(str, items)) + "]"


def _instruction_term(instruction: Instruction) -> str:
    dst, opcode, operands = instruction.dst, instruction.opcode, instruction.operands
    if opcode == "param":
        return f".param {dst} {operands[0]}"
    if opcode == "u32.const":
        return f".const {dst} (.u32 {operands[0]})"
    if opcode == "bool.const":
        value = "true" if operands[0] else "false"
        return f".const {dst} (.bool {value})"
    if opcode in _BINARY:
        return f".bin {dst} .{_BINARY[opcode]} {operands[0]} {operands[1]}"
    if opcode in _ZERO_COMPARISONS:
        return f".eqz {dst} {operands[0]}"
    if opcode == "select":
        return f".select {dst} {operands[0]} {operands[1]} {operands[2]}"
    return f".{_GUARDS[opcode]} {operands[0]}"


def _edge_term(edge: Edge) -> str:
    return f"⟨{edge.target}, {_lean_list(edge.args)}⟩"


def _terminator_term(term: Terminator) -> str:
    if term.opcode == "return":
        return f".ret {term.value}"
    if term.opcode == "trap":
        return f".trap {term.value}"
    if term.opcode == "jump":
        return f".jump {_edge_term(term.edges[0])}"
    yes, no = term.edges
    return f".branch {term.value} {_edge_term(yes)} {_edge_term(no)}"


def _block_term(block: Block) -> str:
    body = _lean_list(map(_instruction_term, block.body))
    return f"⟨{block.id}, {_lean_list(block.params)}, {body}, {_terminator_term(block.terminator)}⟩"


def export_terms(exports: list[Export]) -> str:
    """Produce a Lean term of type `List Dewdrop.ControlDump.Export`."""
    terms = []
    for entry in exports:
        blocks = ",\n     ".join(map(_block_term, entry.blocks))
        terminators = _lean_list(block.terminator.row for block in entry.blocks)
        terms.append(f"⟨{json.dumps(entry.name)}, {entry.index}, ⟨0,\n    [{blocks}]⟩, {terminators}⟩")
    return "[" + ",\n  ".join(terms) + "]"


def candidate_terms(report: bytes, *, stage: str = "as-lifted") -> str:
    """Parse a report and propose candidates for Lean's exact byte checker."""
    return export_terms(parse_report(report, stage=stage))
