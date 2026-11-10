import python

predicate typeName(Expr e, string name) {
  e instanceof Name and e.(Name).getId() = name
  or
  e instanceof Attribute and e.(Attribute).getName() = name
}

from ExceptionHandler h, Expr typ
where typ = h.getType() and
  (
    typeName(typ, "ValueError")
    or
    typ instanceof Tuple and
    exists(Expr e | e = typ.(Tuple).getASubExpression() and typeName(e, "ValueError"))
  )
select h, typ, "Exception handler catches the specified exception."
