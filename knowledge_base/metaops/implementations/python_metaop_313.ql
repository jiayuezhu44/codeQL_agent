import python

from FunctionExpr f, Call d
where d = f.getADecoratorCall() and d.getFunc() instanceof Call
select d, "Decorator expression is a call."