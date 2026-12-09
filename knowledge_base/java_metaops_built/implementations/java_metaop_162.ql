import java

/**
 * @id java/metaop-162-record-local
 * @kind problem
 * @problem.severity warning
 */
from LocalVariableDecl l
where l.getType() instanceof Record
select l, "Local variable has record type."
