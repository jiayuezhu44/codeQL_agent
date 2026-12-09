/**
 * @name Record has declared annotations
 * @description Check whether a record has annotations declared directly on it.
 * @kind problem
 * @id java_metaop_310
 */

import java

from Record r
where r.hasDeclaredAnnotation()
select r, "Record has a declared annotation."

