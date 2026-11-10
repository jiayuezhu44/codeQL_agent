import python

predicate callableName(Expr e, string name) {
  e instanceof Name and e.(Name).getId() = name
  or
  e instanceof Attribute and e.(Attribute).getName() = name
  or
  e instanceof Call and callableName(e.(Call).getFunc(), name)
}

from With w, Expr context
where context = w.getContextExpr() and
  callableName(context, "nullcontext")
select w, context, "With uses the specified context manager."
