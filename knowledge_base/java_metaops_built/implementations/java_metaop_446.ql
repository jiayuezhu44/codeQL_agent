/**
 * @name Get ultimate captured definition
 * @description Reports the ultimate definition of a variable captured by a nested executable context.
 * @kind problem
 * @id java_metaop_446
 */
import java
import semmle.code.java.dataflow.SSA

from SsaCapturedDefinition captured, SsaDefinition ultimate
where
  ultimate = captured.getAnUltimateCapturedDefinition()
select ultimate.getLocation(), "Ultimate captured definition"
