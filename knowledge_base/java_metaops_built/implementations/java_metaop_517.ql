/**
 * @name Tainted data passed through sanitizer to sink
 * @description Reports a sink argument that is the result of C.sanitize.
 * @kind problem
 * @id java_metaop_517
 * @problem.severity warning
 */

import java

from MethodCall sinkCall, MethodCall sanitizerCall
where
  sinkCall.getMethod().getName() = "sink" and
  sanitizerCall.getMethod().getName() = "sanitize" and
  sanitizerCall.getMethod().getDeclaringType().getName() = "C" and
  sinkCall.getArgument(0) = sanitizerCall
select sanitizerCall, "Sanitized call result is passed to the sink."
