/**
 * @name Get a declared annotation of record
 * @description Identifies record declarations with at least one declared annotation.
 * @kind problem
 * @id java_metaop_311
 */
import java

from Record r
where r.hasDeclaredAnnotation()
select r, "Record has a declared annotation."

