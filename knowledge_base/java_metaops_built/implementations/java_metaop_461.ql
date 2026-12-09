/**
 * @name Check propagation without redefinition
 * @description Reports a local-variable use reached by its initial definition without an intervening write.
 * @kind problem
 * @id java_metaop_461
 */
import java

from LocalVariableDeclExpr definition, VarAccess use
where
  definition.getInit() = definition.getInit() and
  definition.getVariable() = use.getVariable() and
  use.getEnclosingCallable() = definition.getEnclosingCallable() and
  definition.getLocation().getEndLine() <= use.getLocation().getStartLine() and
  not exists(VarWrite write |
    write.getVariable() = use.getVariable() and
    write.getEnclosingCallable() = use.getEnclosingCallable() and
    definition.getLocation().getEndLine() <= write.getLocation().getStartLine() and
    write.getLocation().getStartLine() <= use.getLocation().getStartLine()
  )
select use, "This use receives the value from the original definition without an intervening redefinition."
