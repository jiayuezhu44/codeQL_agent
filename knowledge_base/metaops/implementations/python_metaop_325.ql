import python


predicate simpleTypeName(Expr e, string name) {
  e instanceof Name and e.(Name).getId() = name
  or
  e instanceof Attribute and e.(Attribute).getName() = name
}

predicate subscriptBaseName(Subscript s, string name) {
  simpleTypeName(s.getValue(), name)
}


from Subscript ann
where subscriptBaseName(ann, "Callable")
select ann, "Type annotation is Callable[...]."
