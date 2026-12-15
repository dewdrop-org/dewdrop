import Dewdrop.KeywordDispatch
import Dewdrop.ShortNameKey
import Lean.Elab.Command

open Lean Elab Command

run_cmd do
  let opcodeSource ← IO.FS.readFile "../self_host/00_schema/ir_opcodes.dew"
  let expected := ["let", "var", "while", "break", "continue", "return", "guard",
    "for", "in", "if", "match", "unsafe", "null", "true", "false", "join"]
  let profiles := [("const HASH_KW_", false), ("const KEY_KW_", true)]
  let mut packedProfile : Option Bool := none
  let mut seen := []
  for line in opcodeSource.splitOn "\n" do
    let line := line.trimAscii.toString
    if let some (prefixText, packed) := profiles.find? (fun profile => line.startsWith profile.1) then
      if let some existing := packedProfile then
        unless packed == existing do
          throwError "Mixed packed-key and legacy hash keyword declarations"
      packedProfile := some packed
      let [name, value] := (line.drop prefixText.length).toString.splitOn ": U64 = "
        | throwError "Unrecognized keyword constant declaration {line}"
      let spelling := name.toLower
      unless name == spelling.toUpper && expected.contains spelling && !seen.contains spelling do
        throwError "Unexpected or repeated keyword constant {name}"
      let digits := if value.endsWith "u64" then (value.dropEnd 3).toString else value
      let some parsed := Syntax.decodeNatLitVal? (digits.replace "_" "")
        | throwError "Invalid U64 literal for keyword {name}"
      let literal := Syntax.mkNatLit parsed
      let word := Syntax.mkStrLit spelling
      if packed then
        elabCommand (← `(example : ($literal : Nat) =
          (Dewdrop.ShortNameKey.pack ($word : String).toUTF8.data.toList).toNat := by decide +kernel))
      else
        elabCommand (← `(example : ($literal : Nat) =
          (Dewdrop.KeywordDispatch.keyOf ($word : String).toUTF8.data.toList).toNat := by decide +kernel))
      seen := spelling :: seen
  unless seen.length == expected.length do
    throwError "Missing keyword constants {expected.filter (!seen.contains ·)}"
  let encoding := if packedProfile == some true then "packed keyword keys" else "legacy keyword hashes"
  unless (← get).messages.hasErrors do
    logInfo m!"Checked {seen.length} {encoding} against production declarations"
