/**
 * @name Assignment value flows to returned local read
 * @description An assignment value reaches a later read of the assigned local variable in a return expression.
 * @kind problem
 * @problem.severity warning
 * @precision medium
 * @id java/metaop471
 */

import java
import semmle.code.java.dataflow.DataFlow

from AssignExpr assignment, LocalVariableDecl variable, VarRead read, ReturnStmt returnStmt
where
  assignment.getDest().(VarAccess).getVariable() = variable and
  read.getVariable() = variable and
  read.getEnclosingCallable() = assignment.getEnclosingCallable() and
  (returnStmt.getExpr() = read or returnStmt.getExpr().getAChildExpr+() = read) and
  DataFlow::localFlow(DataFlow::exprNode(assignment.getRhs()), DataFlow::exprNode(read)) and
  // Track the original assignment write; later writes are not new benchmark sources.
  not exists(VarWrite prior |
    prior.getVariable() = variable and
    prior.getEnclosingCallable() = assignment.getEnclosingCallable() and
    prior != assignment.getDest().(VarWrite) and
    prior.getControlFlowNode().dominates(assignment.getDest().(VarWrite).getControlFlowNode())
  ) and
  not exists(VarWrite overwrite |
    overwrite.getVariable() = variable and
    overwrite.getEnclosingCallable() = assignment.getEnclosingCallable() and
    overwrite != assignment.getDest().(VarWrite) and
    assignment.getDest().(VarWrite).getControlFlowNode().dominates(overwrite.getControlFlowNode()) and
    overwrite.getControlFlowNode().dominates(read.getControlFlowNode())
  )
select assignment.getRhs(),
  "The value assigned to local variable " + variable.getName() +
    " flows to a read returned by this callable."
