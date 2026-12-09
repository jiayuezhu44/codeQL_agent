/**
 * @name Record-typed formal parameter
 * @description Reports formal parameters whose declared type is a record.
 * @kind problem
 * @id java_metaop_063
 */

import java

from Parameter p
where p.getType() instanceof Record
select p, "Formal parameter has record type."
