/**
 * @name Exceptional control flow edge to catch
 * @description Reports exceptional control-flow edges from throw statements to catch handlers.
 * @kind problem
 * @id java_metaop_551
 */
import java
import codeql.controlflow.ControlFlowGraph

from ThrowStmt t, CatchClause c, ControlFlowNode source, ControlFlowNode destination
where
  source.asStmt() = t and
  destination.getAstNode() = c and
  destination = source.getAnExceptionSuccessor()
select t, "Exceptional control flow to catch handler: $@", c, "catch handler"
