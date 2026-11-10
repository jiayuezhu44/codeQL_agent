import python

predicate decoratorName(Expr d, string name) {
  d instanceof Name and d.(Name).getId() = name
  or
  d instanceof Attribute and d.(Attribute).getName() = name
  or
  d instanceof Call and decoratorName(d.(Call).getFunc(), name)
}

from Function f, Expr d
where d = f.getADecorator() and decoratorName(d, "marker")
select f, d, "Function decorator matches the specified name."
