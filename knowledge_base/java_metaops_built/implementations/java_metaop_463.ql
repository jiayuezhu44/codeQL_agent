/**
 * @name Map expressions to data-flow nodes
 * @description Selects addition expressions and their corresponding data-flow nodes.
 * @kind problem
 * @id java_metaop_463
 */
import java
import semmle.code.java.dataflow.DataFlow

from AddExpr e, DataFlow::Node n
where n.asExpr() = e
select e, "Expression mapped to data-flow node: " + e.toString()
