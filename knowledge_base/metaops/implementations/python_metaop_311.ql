import python

from FunctionExpr function, Call decorator, Expr arg
where decorator = function.getADecoratorCall() and
  arg = decorator.getAnArg() and
  (decorator.getFunc() instanceof Call or arg instanceof IntegerLiteral)
select decorator, arg, "Decorator call argument."