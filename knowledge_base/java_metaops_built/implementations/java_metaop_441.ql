/**
 * @name Get SSA definition created by a variable write
 * @description Identifies explicit variable writes that create SSA definitions.
 * @kind problem
 * @id java_metaop_441
 */
import java
import semmle.code.java.dataflow.SSA

from SsaExplicitUpdate definition
select definition.getDefiningExpr(), "This variable write creates an SSA definition."
