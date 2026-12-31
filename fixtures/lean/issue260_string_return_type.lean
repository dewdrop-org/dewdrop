-- Regression fixture for GitHub issue #260:
-- Return type inference on unannotated/unresolved-type `def`/`abbrev`,
-- `abbrev` aliases to `String` (both `abbrev T := String` and `abbrev T : Type := String`),
-- `String` concatenation (`++`), string interpolation (`s!"..."`), and `private def`.

abbrev Uuid := String
abbrev TypedUuid : Type := String

def url := "https://example.org/provenstream/commit/0123456789abcdef"
def msg := "hello" ++ " world"
def flag := true
def ann : Uuid := "a0000000-0000-4000-8000-000000000001"
def ann2 : TypedUuid := "b0000000-0000-4000-8000-000000000002"
def extId : UnknownExternalId := "c0000000-0000-4000-8000-000000000003"
def eml (n : String) : String := s!"https://example.org/mail/{n}.eml"
def inbound := eml "inbound"
private def secret := "private-value"

def echoUuid (u : Uuid) : Uuid :=
  let copy : Uuid := u
  copy

def pickLabel (b : Bool) :=
  if b then "yes" else "no"

def buildGreeting :=
  let head := "hi"
  head ++ "!"

def idString (s : String) := s

def isEqual := 1 == 1

def main : IO UInt32 := do
  let _ := url
  let _ := msg
  let _ := echoUuid ann
  let _ := ann2
  let _ := extId
  let _ := inbound
  let _ := secret
  let _ := pickLabel flag
  let _ := buildGreeting
  let _ := idString "ok"
  if flag && isEqual then
    return 0
  else
    return 1
