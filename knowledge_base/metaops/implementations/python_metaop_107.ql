import python

predicate hasTypeName(Expr e, string name) {
  e instanceof Name and e.(Name).getId() = name
  or
  e instanceof Attribute and e.(Attribute).getName() = name
}

from Parameter p, Expr ann
where ann = p.getAnnotation() and
  (
    hasTypeName(ann, "int")
    or
    ann instanceof Subscript and
    hasTypeName(ann.(Subscript).getValue(), "int")
  )
select p, ann, "Parameter type annotation matches the specified type."
