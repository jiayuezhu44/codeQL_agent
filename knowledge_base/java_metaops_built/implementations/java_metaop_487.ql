/**
 * @name Global data-flow source parameter
 * @description Identifies the sole input parameter of C.m.
 * @kind problem
 * @id java_metaop_487
 */
import java

from Parameter input
where input.getName() = "input" and
  input.getCallable().getName() = "m" and
  input.getCallable().getDeclaringType().getName() = "C" and
  input.getCallable().getNumberOfParameters() = 1
select input, "This parameter is the configured global data-flow source."
