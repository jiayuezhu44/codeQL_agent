/**
 * @name Value preserved through cast to long
 * @description Checks value flow through a cast to long.
 * @kind problem
 * @id java/value-preserved-through-cast-to-long
 * @problem.severity warning
 */
import java
import semmle.code.java.dataflow.DataFlow

from CastExpr cast
where
  cast.getType().(PrimitiveType).hasName("long") and
  DataFlow::localFlow(DataFlow::exprNode(cast.getExpr()), DataFlow::exprNode(cast))
select cast, "Value is preserved through cast to long."
