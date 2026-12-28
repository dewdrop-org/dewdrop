// Pure-Rust Cargo `[lib] proc-macro = true` crate executed 100% inside
// Dewdrop's shared SSA-tape comptime interpreter (`FeCtVm`) — zero subprocesses,
// zero `.so`/`.dylib` plugins, deterministic across x86-64/Wasm32/AArch64/RV64.
extern crate proc_macro;
use proc_macro::TokenStream;

// Helper function inside the proc-macro crate (exercises `FE_CT_STATUS_YIELD_NEED_CALLEE`!)
fn build_sum_expr(input: TokenStream) -> TokenStream {
    let mut expr = TokenStream::new();
    let count = input.field_count();
    let mut i: usize = 0;
    while i < count {
        if i > 0 {
            expr.push_str(" + ");
        }
        let fname = input.field_name(i);
        expr.push_str("(self.");
        expr.push_stream(fname);
        expr.push_str(" as i64)");
        i += 1;
    }
    if count == 0 {
        expr.push_str("0i64");
    }
    expr
}

// 1. Custom derive macro: generates `impl <Name> { pub fn sum_fields(&self) -> i64 }`
//    plus cross-language C-ABI exports `<Name>_field_count` and `<Name>_sum_fields`.
#[proc_macro_derive(SumFields)]
pub fn derive_sum_fields(input: TokenStream) -> TokenStream {
    let name = input.item_name();
    let fc = input.field_count() as u64;
    let sum_expr = build_sum_expr(input);

    let mut out = TokenStream::new();
    out.push_str("impl ");
    out.push_stream(name.clone());
    out.push_str(" {\n    pub fn sum_fields(&self) -> i64 {\n        ");
    out.push_stream(sum_expr);
    out.push_str("\n    }\n}\n");

    out.push_str("#[no_mangle]\npub extern \"C\" fn pm_field_count_");
    out.push_stream(name.clone());
    out.push_str("() -> u32 { ");
    out.push_u64(fc);
    out.push_str("u32 }\n");

    out.push_str("#[no_mangle]\npub extern \"C\" fn pm_sum_fields_");
    out.push_stream(name.clone());
    out.push_str("(p: &");
    out.push_stream(name);
    out.push_str(") -> i64 { p.sum_fields() }\n");
    out
}

// 2. Attribute proc-macro: keeps the annotated function AND generates a
//    cross-language `<name>_doubled(x: i64) -> i64` wrapper.
#[proc_macro_attribute]
pub fn export_doubled(_attr: TokenStream, item: TokenStream) -> TokenStream {
    let name = item.item_name();
    let mut out = TokenStream::new();
    out.push_stream(item);
    out.push_str("\n#[no_mangle]\npub extern \"C\" fn ");
    out.push_stream(name.clone());
    out.push_str("_doubled(x: i64) -> i64 { ");
    out.push_stream(name);
    out.push_str("(x) * 2i64 }\n");
    out
}

// 3. Function-like item-position proc-macro: `make_scale_fn!(fn_name, factor);`
#[proc_macro]
pub fn make_scale_fn(input: TokenStream) -> TokenStream {
    let fname = input.arg_at(0);
    let factor = input.arg_u64(1);
    let mut out = TokenStream::new();
    out.push_str("#[no_mangle]\npub extern \"C\" fn ");
    out.push_stream(fname);
    out.push_str("(x: i64) -> i64 { x * ");
    out.push_u64(factor);
    out.push_str("i64 }\n");
    out
}

// 4. Function-like expression-position proc-macro: `comptime_sum!(10, 20, 12)`
#[proc_macro]
pub fn comptime_sum(input: TokenStream) -> TokenStream {
    let n = input.arg_count();
    let mut total: u64 = 0;
    let mut i: usize = 0;
    while i < n {
        total += input.arg_u64(i);
        i += 1;
    }
    let mut out = TokenStream::new();
    out.push_u64(total);
    out.push_str("i64");
    out
}
