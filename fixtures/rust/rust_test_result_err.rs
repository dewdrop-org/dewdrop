// Regression fixture: Rust `#[test]` functions returning `Result<(), E>` must pass on
// `Ok(())` and fail cleanly (exit 70, never exit 0 or SIGSEGV 139) on `Err(...)` for
// both narrow (`i32`) and wide/sret (`&'static str`, `String`, struct) error types.

struct WideErr {
    code: i32,
    lo: i64,
    hi: i64,
}

fn err_helper_str() -> Result<i32, &'static str> {
    Err("helper failed")
}

#[test]
fn plain() {
    assert_eq!(1 + 1, 2);
}

#[test]
#[should_panic]
fn skipped_should_panic() {
    panic!("expected skip");
}

#[test]
fn good_i32() -> Result<(), i32> {
    Ok(())
}

#[test]
fn bad_i32() -> Result<(), i32> {
    Err(2)
}

#[test]
fn good_str() -> Result<(), &'static str> {
    Ok(())
}

#[test]
fn bad_str() -> Result<(), &'static str> {
    Err("boom")
}

#[test]
fn good_string() -> Result<(), String> {
    Ok(())
}

#[test]
fn bad_string() -> Result<(), String> {
    Err(String::from("boom"))
}

#[test]
fn bad_struct() -> Result<(), WideErr> {
    Err(WideErr {
        code: 3,
        lo: 10,
        hi: 20,
    })
}

#[test]
fn bad_try_str() -> Result<(), &'static str> {
    let _v = err_helper_str()?;
    Ok(())
}
