import python

from FunctionDef n, Class c
where c = n.getDefinedFunction().getEnclosingScope()
select n, c, "Nearest enclosing class of this node."