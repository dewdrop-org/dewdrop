-- B11 negative regression: unknown import under Init.* must fail.
import Init.DoesNotExist

def main : UInt32 := 0
