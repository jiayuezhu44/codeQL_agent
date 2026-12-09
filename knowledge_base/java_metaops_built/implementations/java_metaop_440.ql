/**
 * @id java_metaop_440
 * @kind problem
 * @problem.severity warning
 */
import java
import semmle.code.java.dataflow.SSA

from VarRead read, SsaDefinition definition
where definition.getARead() = read
select definition, "SSA definition reaching this expression."
