import python

predicate decoratorName(Expr d, string name) {
  d instanceof Name and d.(Name).getId() = name
  or
  d instanceof Attribute and d.(Attribute).getName() = name
  or
  d instanceof Call and decoratorName(d.(Call).getFunc(), name)
}

predicate decoratorFromFunctools(Expr d) {
  exists(Attribute a, Name moduleName |
    (a = d or d instanceof Call and a = d.(Call).getFunc()) and
    moduleName = a.getObject() and
    moduleName.getId() = "functools"
  )
  or
  exists(ImportMember imported |
    imported.getName() = "lru_cache" and
    imported.getImportedModuleName().matches("functools.%") and
    decoratorName(d, imported.getName())
  )
}

from Function f, Expr d
where d = f.getADecorator() and decoratorFromFunctools(d)
select d, f, "Decorator comes from the specified module."
