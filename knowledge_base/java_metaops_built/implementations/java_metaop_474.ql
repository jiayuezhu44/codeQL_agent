/**
 * @name Return expression flows to id call result
 * @description Finds id() call results that receive a returned value.
 * @kind problem
 * @id java_metaop_474
 */
import java

from ReturnStmt ret, MethodCall call
where
  call.getMethod().getName() = "id" and
  ret.getEnclosingCallable() = call.getMethod()
select call, "This id() call result receives a returned value."

