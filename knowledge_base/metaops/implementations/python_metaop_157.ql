/**
 * Finds variables that shadow a same-named variable in their immediately
 * enclosing lexical scope.
 */
import python

from Variable innerVar, Variable outerVar,
     Scope innerScope, Scope outerScope
where
  innerScope = innerVar.getScope() and
  outerScope = innerScope.getEnclosingScope() and
  outerVar.getScope() = outerScope and
  outerVar.getId() = innerVar.getId()
select innerVar, outerVar, "Variable shadows an outer-scope variable"
