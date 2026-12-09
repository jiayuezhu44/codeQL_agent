/**
 * @name Get monitor lock expression
 * @description Reports the field-access monitor expression of each synchronized statement.
 * @kind problem
 * @id java/monitor-lock-expression
 * @problem.severity recommendation
 */
import java

from SynchronizedStmt sync, FieldAccess monitor
where sync.getExpr() = monitor
select monitor, "Monitor lock expression."
