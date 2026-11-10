import python
from StringLiteral ann
where exists(Parameter p | ann = p.getAnnotation())
   or exists(AnnAssign a | ann = a.getAnnotation())
   or exists(Function f, FunctionExpr fe | fe = f.getDefinition() and ann = fe.getReturns())
select ann, "String-valued type annotation (forward-reference candidate)."
