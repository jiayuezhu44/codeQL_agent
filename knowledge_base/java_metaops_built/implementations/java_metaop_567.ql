/**
 * @id java/metaop-567/thread-start-call
 * @kind problem
 * @problem.severity warning
 */
import java

from MethodCall call
where
  call.getMethod().hasName("start") and
  call.getMethod().getDeclaringType().hasQualifiedName("java.lang", "Thread")
select call, "Thread start call."
