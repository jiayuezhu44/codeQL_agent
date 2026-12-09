/**
 * @name Initial SSA value for parameter
 * @description Gets the initial SSA value for each parameter.
 * @kind problem
 * @id java/initial-ssa-value-for-parameter
 */
import java
import semmle.code.java.dataflow.SSA

from SsaParameterInit init
select init, "Initial SSA value for parameter."
