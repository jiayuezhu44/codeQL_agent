/**
 * @name Get expression represented by a data-flow node
 * @description Gets the expression corresponding to a data-flow node.
 * @kind problem
 * @id java_metaop_465
 * @problem.severity warning
 */

import semmle.code.java.dataflow.DataFlow

from DataFlow::Node n, Expr e
where n.asExpr() = e
select e, "Expression represented by this data-flow node."

