/**
 * @name Methods returning record types
 * @description Finds methods whose declared return type is a record.
 * @kind problem
 * @id java/java_metaop_084
 * @severity recommendation
 */

import java

from Method m, Record r
where m.getReturnType() = r
select m, "Method returns a record type."
