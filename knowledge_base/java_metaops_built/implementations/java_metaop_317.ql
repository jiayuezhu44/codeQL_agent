/**
 * @name Private enum declaration
 * @description Checks whether an enum declaration is private.
 * @kind problem
 * @id java_metaop_317
 */
import java

from EnumType e
where e.isPrivate()
select e, "This enum is declared private."
