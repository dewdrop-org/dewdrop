-- B11 negative regression: unknown import under Std.* must fail.
import Std.NotARealModule

def main : UInt32 := 0
