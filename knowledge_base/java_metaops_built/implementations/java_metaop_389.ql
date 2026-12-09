/**
 * @name Control-flow element may execute after another element
 * @description Reports control-flow element B when there is a possible execution path in which B executes strictly after A.
 * @kind problem
 * @severity warning
 * @problem.severity warning
 * @id java/metaop-389
 */

import java

/** Holds if s declares the local variable with the given name. */
predicate declares(LocalVariableDeclStmt s, string name) {
  s.getVariable(1).getName() = name
}

/** Holds if b may execute strictly after a in the same callable. */
predicate mayExecuteAfter(LocalVariableDeclStmt a, LocalVariableDeclStmt b) {
  a != b and
  declares(a, "a") and
  declares(b, "b") and
  a.getEnclosingCallable() = b.getEnclosingCallable() and
  b.getControlFlowNode() = a.getControlFlowNode().getASuccessor+()
}

from LocalVariableDeclStmt a, LocalVariableDeclStmt b
where mayExecuteAfter(a, b)
select b, "This declaration may execute after $@.", a, "the earlier declaration"

