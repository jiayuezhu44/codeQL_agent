/**
 * @name Check one-step local flow
 * @description Reports a read reached in one local flow step from a local initializer.
 * @kind problem
 * @id java_metaop_467
 */
import java
import semmle.code.java.dataflow.DataFlow

from LocalVariableDeclExpr sourceDecl, LocalVariableDeclExpr sinkDecl,
     Expr initializer, VarAccess read, DataFlow::Node source, DataFlow::Node sink
where
  sourceDecl != sinkDecl and
  initializer = sourceDecl.getInit() and
  sinkDecl.getInit() = read and
  read instanceof VarRead and
  source = DataFlow::exprNode(initializer) and
  sink = DataFlow::exprNode(read) and
  DataFlow::localFlowStep(source, sink)
select read, "This value flows here in one local step."
