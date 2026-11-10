import python
from Call call, Expr arg
where arg = call.getAnArg()
select call, arg, "Argument expression; infer its type using CodeQL type/points-to analysis rather than toString()."
