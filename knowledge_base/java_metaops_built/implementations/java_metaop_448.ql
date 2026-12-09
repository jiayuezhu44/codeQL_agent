/**
 * @name Get definition reaching a variable use
 * @description Reports a local variable definition that reaches a read with no intervening write.
 * @kind problem
 * @id java/metaop_448
 * @problem.severity recommendation
 */

import java

from LocalVariableDeclExpr definition, VarRead read
where
  definition.getVariable() = read.getVariable() and
  definition.getLocation().getStartLine() <= read.getLocation().getStartLine() and
  not exists(VarWrite write |
    write.getVariable() = read.getVariable() and
    definition.getLocation().getStartLine() <= write.getLocation().getStartLine() and
    definition.getLocation().getStartColumn() < write.getLocation().getStartColumn() and
    write.getLocation().getStartLine() <= read.getLocation().getStartLine() and
    write.getLocation().getStartColumn() < read.getLocation().getStartColumn()
  )
select definition, "This definition reaches the variable read."
