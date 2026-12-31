-- Issue #257 fail-closed negative fixture: unresolved type name must still be rejected.
import Lean.Environment

def rejectUnknown (x : DefinitelyUnresolvedType257) : DefinitelyUnresolvedType257 := x
