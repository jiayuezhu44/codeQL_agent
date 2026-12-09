/**
 * @name Get name of target class
 * @description Identifies the top-level class named Target.
 * @kind problem
 * @id java_metaop_001
 */
import java

from TopLevelClass c
where c.getName() = "Target"
select c, "Target class declaration"
