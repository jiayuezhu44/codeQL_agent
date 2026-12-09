/**
 * @name Map parameter to data-flow node
 * @description Maps each declared Java parameter to its data-flow parameter node.
 * @kind problem
 * @id java/metaop-464
 * @problem.severity warning
 */

import semmle.code.java.dataflow.DataFlow

from DataFlow::ExplicitParameterNode node
select node, "Parameter mapped to data-flow node."
