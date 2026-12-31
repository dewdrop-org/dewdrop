-- Regression fixture for real-world slean_suite integration traps:
-- 1. Omitted struct-literal default fields (Option String := none, UInt32 := 0, Nat := 0)
-- 2. Checked optional indexing `s[i]?` on runtime arrays
-- 3. `deriving Inhabited` on structs containing String and Option fields

structure StreamState where
  stream : String
  opener : Option String := none
  count : UInt32 := 0
  deriving Inhabited

def StreamState.init (s : String) : StreamState :=
  { stream := s }

structure Config where
  host : String
  port : UInt32
  token : Option UInt32
  deriving Inhabited

def safeElem (xs : Array UInt32) (i : UInt32) : Option UInt32 :=
  xs[i]?

def defaultConfig : Config :=
  { host := "localhost", port := 8080, token := none }

def main : IO Unit := do
  let st := StreamState.init "demo"
  let cfg := defaultConfig
  let _ := safeElem #[10, 20, 30] 1
  if st.stream == "demo" && cfg.port == 8080 && st.count == 0 then
    pure ()
  else
    pure ()
