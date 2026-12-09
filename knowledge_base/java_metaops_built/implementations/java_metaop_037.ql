/**
 * @name Get the name of method
 * @description Selects the name element of an explicitly declared ordinary method named target.
 * @kind problem
 * @id java_metaop_037
 */

import java

from Callable c
where c.getName() = "target" and not c instanceof Constructor
select c, "Method name is target"
