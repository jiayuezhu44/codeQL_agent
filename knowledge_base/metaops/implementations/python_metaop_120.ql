import python

from Call call, Expr arg
where
  // MAIN: Call.getArg(int) returns the positional expression.
  // C1: the configured zero-based position is supplied as a parameter.
  call.getArg(<TARGET_POSITION>) = arg
select call, arg, "Call argument at the specified position."
