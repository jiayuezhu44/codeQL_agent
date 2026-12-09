/**
 * @name Shared field write outside synchronization
 * @description Reports writes to instance fields outside synchronized regions.
 * @kind problem
 * @id java_metaop_571
 */
import java

from FieldWrite write, InstanceField field
where write.getField() = field and
  not exists(SynchronizedStmt sync |
    sync.getBlock().getParent*() = write.getEnclosingStmt().getParent()
  )
select write, "Shared field is written outside synchronization."

