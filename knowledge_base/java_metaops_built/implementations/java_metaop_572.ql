/**
 * @id java_metaop_572
 * @kind problem
 * @problem.severity warning
 */
import java

from FieldRead read, InstanceField field
where
  read.getField() = field and
  not exists(SynchronizedStmt sync |
    sync.getLocation().getStartLine() <= read.getLocation().getStartLine() and
    sync.getLocation().getEndLine() >= read.getLocation().getEndLine()
  )
select read, "Read of shared instance field outside synchronization."
