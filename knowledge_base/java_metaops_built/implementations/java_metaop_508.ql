/**
 * @name Get global-flow sources
 * @description Identifies the input parameter used as a global-flow source.
 * @kind problem
 * @id java_metaop_508
 */
import java

from Parameter input, Method method, RefType owner
where
  input.getName() = "input" and
  method.getParameter(0) = input and
  method.getName() = "m" and
  owner = method.getDeclaringType() and
  owner.getName() = "C" and
  method.getNumberOfParameters() = 1
select input, "Global-flow source."
