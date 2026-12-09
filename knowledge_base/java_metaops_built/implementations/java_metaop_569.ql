/**
 * @name Executor task submission
 * @description Identifies calls to ExecutorService.submit with a task argument.
 * @kind problem
 * @problem.severity warning
 * @id java/metaop-569
 */
import java

from MethodCall call, Method method
where
  call.getMethod() = method and
  method.getName() = "submit" and
  method.getDeclaringType().hasQualifiedName("java.util.concurrent", "ExecutorService") and
  call.getNumArgument() = 1
select call, "ExecutorService task submission"
