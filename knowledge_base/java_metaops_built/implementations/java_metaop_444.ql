import java
import semmle.code.java.dataflow.SSA

/**
 * @id java_metaop_444
 * @kind problem
 * @problem.severity recommendation
 */
from SsaVariable ssa
select ssa.getBasicBlock(), "Basic block containing this SSA variable."
