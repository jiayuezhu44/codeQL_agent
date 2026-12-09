/**
 * @name Path may bypass a node
 * @description Detects a conditional local declaration that can be skipped while execution reaches a later statement.
 * @kind problem
 * @id java/metaop/408
 * @problem.severity warning
 */
import java

from IfStmt branch, LocalVariableDeclStmt checkStmt, LocalVariableDeclStmt later
where
  branch.getEnclosingCallable() = checkStmt.getEnclosingCallable() and
  checkStmt.getEnclosingCallable() = later.getEnclosingCallable() and
  branch.getThen() = checkStmt.getParent() and
  checkStmt.getLocation().getStartLine() <= later.getLocation().getStartLine() and
  later.getLocation().getStartColumn() > checkStmt.getLocation().getStartColumn()
select checkStmt, "This node may be bypassed on a path reaching " + later.toString() + "."
