"""Shared fixture for a Dew package built from several source files."""


def package_sources(directory):
    return tuple(directory / name for name in (
        "app/main.dew", "math/types.dew", "math/math.dew", "base/base.dew", "more/more.dew",
    ))


def prepare_package(directory):
    sources = {
        "app/main.dew": """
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
        "math/types.dew": """
struct MathBox<t> { value: t }
fn wrap<t>(x: t) -> MathBox<t> { MathBox::{ value: x } }
fn identity<t>(x: t) -> t { x }
fn unused(x: U32) -> U32 { x + 1 }
pub fn twice(x: U32) -> U32 { x * 2 }
""",
        "math/math.dew": """
fn plus(value: U32, addend: U32) -> U32 {
    let adjustment: Result<U32, U32> = plus_one(addend);
    match adjustment { Result::Ok(n) => twice(value) + n + 8; Result::Err(_) => 0 }
}
""",
        "base/base.dew": """
fn plus_one(value: U32) -> Result<U32, U32> { Result::Ok(identity(value) + 1) }
""",
        "more/more.dew": """
fn helper(x: U32) -> U32 { x * 3 }
fn triple(x: U32) -> Result<U32, U32> { Result::Ok(helper(x)) }
""",
    }
    for name, source in sources.items():
        path = directory / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source.lstrip(), encoding="utf-8", newline="\n")
    return package_sources(directory)
