/**
 * @name Null check dominates string length call
 * @description Detects a null equality check that dominates a length call on the same variable.
 * @kind problem
 * @id java/mandatory-null-check-before-length
 * @problem.severity warning
 */
import java

from IfStmt check, MethodCall call, ReferenceEqualityTest eq, VarAccess checkedVar, VarAccess receiver
where
  check.getCondition() = eq and
  eq.getAnOperand() = checkedVar and
  eq.getAnOperand() instanceof NullLiteral and
  receiver = call.getQualifier().(VarAccess) and
  checkedVar.getVariable() = receiver.getVariable() and
  call.getMethod().hasName("length") and
  call.getNumArgument() = 0 and
  check.getEnclosingCallable() = call.getEnclosingCallable() and
  check.getControlFlowNode().dominates(call.getControlFlowNode())
select call, "A null check dominates this length call."
