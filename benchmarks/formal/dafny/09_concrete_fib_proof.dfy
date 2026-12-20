// Formal Verification Benchmark 09: Concrete specification / executable proof
function Fib(n: nat): nat
  decreases n
{
  if n == 0 then 0 else if n == 1 then 1 else Fib(n - 1) + Fib(n - 2)
}

method FibIter(n: nat) returns (res: nat)
  ensures res == Fib(n)
{
  if n == 0 { return 0; }
  var a: nat := 0;
  var b: nat := 1;
  var i: nat := 0;
  while i < n
    invariant 0 <= i <= n
    invariant a == Fib(i) && b == Fib(i + 1)
    decreases n - i
  {
    var next := a + b;
    a := b;
    b := next;
    i := i + 1;
  }
  return a;
}

lemma FibSpecChecks()
  ensures Fib(0) == 0
  ensures Fib(1) == 1
  ensures Fib(10) == 55
{
  assert Fib(2) == 1;
  assert Fib(3) == 2;
  assert Fib(4) == 3;
  assert Fib(5) == 5;
  assert Fib(6) == 8;
  assert Fib(7) == 13;
  assert Fib(8) == 21;
  assert Fib(9) == 34;
}
