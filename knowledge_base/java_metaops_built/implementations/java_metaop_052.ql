/**
 * @name Formal parameter of char type
 * @description Reports formal parameters declared with primitive char type.
 * @kind problem
 * @id java_metaop_052
 */

import java

from Parameter p
where p.getType().hasName("char")
select p, "Formal parameter has primitive char type."
