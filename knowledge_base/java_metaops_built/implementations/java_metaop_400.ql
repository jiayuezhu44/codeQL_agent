/**
 * @name Continue targets a for loop
 * @description Detects continue statements whose target is a for loop.
 * @kind problem
 * @id java_metaop_400
 */
import java

from ContinueStmt c, ForStmt f
where
  (
    not exists (LabeledStmt label |
      label = c.getTargetLabel()
    ) and
    f = c.getParent*() and
    not exists (LoopStmt inner |
      inner = c.getParent*() and
      inner != f and
      f = inner.getParent*()
    )
  )
  or
  exists (LabeledStmt label |
    label = c.getTargetLabel() and
    f = label.getStmt()
  )
select c, "This continue targets a for loop."
