/**
 * @name Condition controls statement execution
 * @description Identifies a condition that determines whether a statement executes.
 * @kind problem
 * @id java_metaop_411
 */
import java

from IfStmt ifStmt, Expr condition, LocalVariableDeclStmt statement
where
  condition = ifStmt.getCondition() and
  statement.getParent*() = ifStmt.getThen()
select condition, "This condition controls execution of a statement."
