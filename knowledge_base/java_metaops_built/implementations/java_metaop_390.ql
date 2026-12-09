/**
 * @name Get true successor of a condition
 * @description Reports calls to hit() in the true branch of an if statement.
 * @kind problem
 * @id java_metaop_390
 */
import java

from IfStmt ifs, MethodCall call
where
  call.getCallee().toString() = "hit" and
  call.getEnclosingCallable() = ifs.getEnclosingCallable() and
  ifs.getThen().getAChild*() = call.getEnclosingStmt()
select call, "This hit() call is in the true branch of this condition."
