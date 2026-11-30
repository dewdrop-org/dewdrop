"""Shared fixtures for selective imports across Dew projects."""

from pathlib import Path


def prepare_package(directory: Path) -> Path:
    sources = {
        "app/main.dew": """
import { plus, MathBox, wrap, identity } from "../math/package.dew";
import { triple } from "../more/package.dew";
enum Option<t> { Local(t) }
pub fn main() -> U32 {
    let box: MathBox<U32> = wrap(5u32);
    let left = plus(identity(box.value), 2);
    let local: Option<U32> = Option::Local(left);
    let outcome: Result<U32, U32> = triple(7);
    let right = match outcome { Result::Ok(value) => value; Result::Err(_) => 0 };
    match local { Option::Local(value) => value + right }
}
""",
        "math/package.dew": """
import "math.dew";
import { plus_one } from "../base/package.dew";
struct MathBox<t> { value: t }
fn wrap<t>(x: t) -> MathBox<t> { MathBox::{ value: x } }
fn identity<t>(x: t) -> t { x }
pub fn unused(x: U32) -> U32 { x + 1 }
pub fn main() -> U32 { 7 }
""",
        "math/math.dew": """
fn helper(x: U32) -> U32 { x * 2 }
fn plus(value: U32, addend: U32) -> U32 {
    let adjustment: Option<U32> = plus_one(addend);
    match adjustment { Option::Some(n) => helper(value) + n + 8; Option::None => 0 }
}
""",
        "base/package.dew": """
import { identity } from "../math/package.dew";
fn plus_one(value: U32) -> Option<U32> { Option::Some(identity(value) + 1) }
""",
        "more/package.dew": """
fn helper(x: U32) -> U32 { x * 3 }
fn triple(x: U32) -> Result<U32, U32> { Result::Ok(helper(x)) }
""",
        "app/unselected.dew": """
import { plus } from "../math/package.dew";
pub fn main() -> U32 { helper(5) }
""",
        "app/missing.dew": """
import { unknown } from "../math/package.dew";
pub fn main() -> U32 { 42 }
""",
        "app/collision.dew": """
import { helper } from "../math/package.dew";
import { helper } from "../more/package.dew";
pub fn main() -> U32 { helper(5) }
""",
        "app/transitive.dew": """
import { plus_one } from "../math/package.dew";
pub fn main() -> U32 { plus_one(5) }
""",
    }
    for name, source in sources.items():
        path = directory / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source.lstrip(), encoding="utf-8", newline="\n")
    return directory / "app" / "main.dew"


def check_package_rejections(entry, compile_file):
    markers = {"unselected": b"helper(5)", "missing": b"unknown", "collision": b"helper }",
               "transitive": b"plus_one }"}
    for name, marker in markers.items():
        source = entry.with_name(name + ".dew")
        status, output, diagnostic = compile_file(source, "wasm32")
        position = source.read_bytes().rindex(marker)
        if (status != 1 or output or f"at byte {position} in ".encode() not in diagnostic or
                not diagnostic.endswith((name + ".dew\n").encode())):
            raise RuntimeError(f"{name}: expected package source diagnostic, status {status}, {diagnostic!r}")
