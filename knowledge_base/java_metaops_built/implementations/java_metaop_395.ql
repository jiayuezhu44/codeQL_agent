/**
 * @name Get exit CFG node of callable
 * @description Reports the exit control-flow node for each callable.
 * @kind problem
 * @id java_metaop_395
 */
import java

from Callable c, ControlFlow::ExitNode exit
where exit.getEnclosingCallable() = c and
  not c instanceof Constructor
select exit, "Exit CFG node of callable."

