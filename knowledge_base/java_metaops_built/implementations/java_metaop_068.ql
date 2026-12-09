/**
 * @name Final formal parameter
 * @description Reports formal parameters declared with the final modifier.
 * @kind problem
 * @id java_metaop_068
 */
import java

from Parameter p
where p.isFinal()
select p, "Formal parameter is final."
