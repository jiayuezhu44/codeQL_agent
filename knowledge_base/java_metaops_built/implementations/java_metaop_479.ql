/**
 * @name Boolean value flows into an if condition
 * @description Reports a boolean variable read that flows into an if condition.
 * @kind problem
 * @id java_metaop_479
 */
import java
import semmle.code.java.dataflow.DataFlow

from Expr source, IfStmt stmt
where
  source.getType() instanceof PrimitiveType and
  source.getType().(PrimitiveType).hasName("boolean") and
  source instanceof VarRead and
  DataFlow::localFlow(DataFlow::exprNode(source), DataFlow::exprNode(stmt.getCondition()))
select source, "Boolean value flows into this if condition."
