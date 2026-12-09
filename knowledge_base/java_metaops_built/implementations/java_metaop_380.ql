/**
 * @name Recursive method call
 * @description Identifies a call that targets the method containing it.
 * @kind problem
 * @problem.severity warning
 * @id java/recursive-method-call
 */
import java

from MethodCall call
where call.getMethod() = call.getEnclosingCallable()
select call, "This call is recursive."

