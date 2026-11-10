import python

predicate decoratorName(Expr d, string name) {
  d instanceof Name and d.(Name).getId() = name
  or
  d instanceof Attribute and d.(Attribute).getName() = name
  or
  d instanceof Call and decoratorName(d.(Call).getFunc(), name)
}

from Class c, Expr d
where d = c.getADecorator() and decoratorName(d, "marker")
select c, d, "Class decorator matches the specified name."
