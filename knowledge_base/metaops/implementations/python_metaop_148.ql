import python

predicate hasTypeName(Expr e, string name) {
  e instanceof Name and e.(Name).getId() = name
  or
  e instanceof Attribute and e.(Attribute).getName() = name
}

from AnnAssign a, Expr ann
where ann = a.getAnnotation() and
  (
    hasTypeName(ann, "int")
    or
    ann instanceof Subscript and
    hasTypeName(ann.(Subscript).getValue(), "int")
  )
select a, ann, "Variable annotation matches the specified type."
