// Regression fixture: Rust `#[test]` functions returning `Result<(), E>` with narrow
// and wide/sret error payloads must pass cleanly when returning `Ok(())`, alongside
// plain `()` and `#[should_panic]` tests.

struct WideErr {
    code: i32,
    lo: i64,
    hi: i64,
}

fn ok_helper_str() -> Result<i32, &'static str> {
    Ok(42)
}

#[test]
fn plain() {
    assert_eq!(2 + 2, 4);
}

#[test]
#[should_panic]
fn skipped_should_panic() {
    panic!("expected skip");
}

#[test]
fn ok_i32() -> Result<(), i32> {
    Ok(())
}

#[test]
fn ok_unit_err() -> Result<(), ()> {
    Ok(())
}

#[test]
fn ok_str() -> Result<(), &'static str> {
    Ok(())
}

#[test]
fn ok_string() -> Result<(), String> {
    Ok(())
}

#[test]
fn ok_struct() -> Result<(), WideErr> {
    Ok(())
}

#[test]
fn ok_try_str() -> Result<(), &'static str> {
    let v = ok_helper_str()?;
    assert_eq!(v, 42);
    Ok(())
}
