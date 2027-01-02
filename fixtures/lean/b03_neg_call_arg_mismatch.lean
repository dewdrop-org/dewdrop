-- Issue #295 B03 Negative: integer argument passed to Bool parameter -> MUST fail
def b03_takes_bool (b : Bool) : Bool := !b
def b03_bad_call : Bool := b03_takes_bool 1
