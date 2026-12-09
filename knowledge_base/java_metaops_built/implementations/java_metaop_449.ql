/**
 * @name Get one use of a definition
 * @description Reports a read reached by a local variable definition.
 * @kind problem
 * @problem.severity recommendation
 * @id java/metaop-449
 */
import java
import semmle.code.java.dataflow.DefUse

from VariableUpdate def, VarRead use
where defUsePair(def, use)
select use, "Use of a definition"
