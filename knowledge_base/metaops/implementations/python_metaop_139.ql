/**
 * Select module-level Python variables.
 */
import python

from GlobalVariable v
where
  exists(Name store | store = v.getAStore() and
    not store.getId().matches("^__.*") and
    not exists(FunctionDef fd |
      fd.getATarget() = store and
      fd.getScope() = v.getScope()
    )
  )
select v, "Variable is global/module-level."
