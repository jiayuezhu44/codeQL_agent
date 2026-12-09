/**
 * @name Get the name of a record
 * @description Reports each Java record declaration and its declared name.
 * @kind problem
 * @id java_metaop_304
 * @problem.severity recommendation
 */

import java

from Record r
select r, "Record declaration: " + r.getName()

