/**
 * @name Assignment CFG reachability
 * @description Finds assignments to b = 2 that are reachable from a = 1 in the same callable.
 * @kind problem
 * @id java_metaop_388
 */
import java

from LocalVariableDeclExpr a, LocalVariableDeclExpr b, IntegerLiteral ai, IntegerLiteral bi, ControlFlowNode an, ControlFlowNode bn
where
  a.getVariable().getName() = "a" and
  ai = a.getInit() and ai.getIntValue() = 1 and
  b.getVariable().getName() = "b" and
  bi = b.getInit() and bi.getIntValue() = 2 and
  a.getEnclosingCallable() = b.getEnclosingCallable() and
  an.getAstNode() = a and
  bn.getAstNode() = b and
  an.getASuccessor*() = bn
select b, "Assignment to b = 2 is reachable from a = 1."
