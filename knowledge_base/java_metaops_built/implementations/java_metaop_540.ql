/**
 * @name Taint barrier-in for C.sanitize
 * @kind problem
 * @problem.severity warning
 * @id java/metaop-540
 */

import java
import semmle.code.java.dataflow.DataFlow

from MethodCall call
where
  call.getMethod().getName() = "sanitize" and
  call.getMethod().getDeclaringType().getName() = "C"
select call, "This call result is a taint barrier."
