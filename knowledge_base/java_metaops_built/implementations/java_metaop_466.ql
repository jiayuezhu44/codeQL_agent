/**
 * @name Get parameter represented by a data-flow node
 * @description Gets the parameter represented by a data-flow node.
 * @kind problem
 * @id java_metaop_466
 */

import java
import semmle.code.java.dataflow.DataFlow

from DataFlow::Node node, Parameter p
where node.asParameter() = p
select p, "This data-flow node represents this parameter."
