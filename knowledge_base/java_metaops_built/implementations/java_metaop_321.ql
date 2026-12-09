/**
 * @name Enum has declared annotations
 * @id java_metaop_321
 * @description Checks whether an enum has annotations declared directly on it.
 * @kind problem
 * @severity recommendation
 */
import java

from EnumType e
where e.hasDeclaredAnnotation()
select e, "Enum has a declared annotation."
