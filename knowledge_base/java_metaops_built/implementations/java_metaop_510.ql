/**
 * @name Node is blocked by barrier
 * @description Checks whether a sink argument is the result of C.sanitize.
 * @kind problem
 * @problem.severity warning
 * @id java/metaop-510
 */
import java

from MethodCall sinkCall, MethodCall barrierCall
where
  sinkCall.getMethod().hasName("sink") and
  barrierCall.getMethod().hasQualifiedName("", "C", "sanitize") and
  sinkCall.getArgument(0) = barrierCall
select barrierCall, "Node is blocked by barrier"
