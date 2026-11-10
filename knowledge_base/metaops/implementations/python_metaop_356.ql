import python

predicate callableName(Expr e, string name) {
  e instanceof Name and e.(Name).getId() = name
  or
  e instanceof Attribute and e.(Attribute).getName() = name
  or
  e instanceof Call and callableName(e.(Call).getFunc(), name)
}

predicate contextFromContextlib(Expr context) {
  exists(Attribute a, Name moduleName |
    (a = context or context instanceof Call and a = context.(Call).getFunc()) and
    moduleName = a.getObject() and
    moduleName.getId() = "contextlib"
  )
  or
  exists(ImportMember imported |
    imported.getName() = "nullcontext" and
    imported.getImportedModuleName().matches("contextlib.%") and
    callableName(context, imported.getName())
  )
}

from With w, Expr context
where context = w.getContextExpr() and contextFromContextlib(context)
select w, context, "Context manager comes from the specified module."
