/**
 * @name Get task argument submitted to executor
 * @description Reports executor submit calls whose task argument is a variable reference.
 * @kind problem
 * @id java_metaop_570
 */

import java

from MethodCall call, Expr task
where
  call.getMethod().hasName("submit") and
  task = call.getArgument(0) and
  task instanceof VarRead
select task, "Task variable submitted to executor."

