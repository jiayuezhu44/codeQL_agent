import python


predicate simpleTypeName(Expr e, string name) {
  e instanceof Name and e.(Name).getId() = name
  or
  e instanceof Attribute and e.(Attribute).getName() = name
}

predicate subscriptBaseName(Subscript s, string name) {
  simpleTypeName(s.getValue(), name)
}


from Expr ann
where simpleTypeName(ann, "int")
  or
  ann instanceof Subscript and subscriptBaseName(ann.(Subscript), "int")
select ann, "Type annotation matches the specified type."
