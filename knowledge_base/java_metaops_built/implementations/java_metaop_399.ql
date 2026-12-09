/**
 * @name Break exits outer while loop
 * @description Identifies a break that exits a while loop not nested in another loop.
 * @kind problem
 * @problem.severity warning
 * @id java/break-exits-specified-outer-while
 */
import java

from BreakStmt b, WhileStmt w
where b.getTarget() = w and
  not exists(ForStmt f | f = w.getParent*())
select b, "This break exits the specified outer while loop."
