import python

predicate typeName(Expr e, string name) {
  e instanceof Name and e.(Name).getId() = name
  or
  e instanceof Attribute and e.(Attribute).getName() = name
}

from ExceptionHandler handler, Expr caughtType
where
  // MAIN and C1: official ExceptionHandler.getType() path to Expr.
  caughtType = handler.getType() and
  // C1 terminal check: direct type or an immediate caught-type tuple item.
  (
    typeName(caughtType, "BaseException")
    or
    caughtType instanceof Tuple and
    exists(Expr item |
      item = caughtType.(Tuple).getASubExpression() and
      typeName(item, "BaseException")
    )
  )
select handler, caughtType, "Exception handler catches BaseException."
