/**
 * @name Public Target class
 * @description Checks whether the class Target is public.
 * @kind problem
 * @id java_metaop_007
 */
import java

from TopLevelClass c
where c.getName() = "Target" and c.isPublic()
select c, "Class Target is public."
