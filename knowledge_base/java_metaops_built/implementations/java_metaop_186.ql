/**
 * @name Array variable access
 * @description Reports variable accesses whose resolved type is an array.
 * @kind problem
 * @id java_metaop_186
 */

import java

from VarRead access
where access.getType() instanceof Array
select access, "Variable access has array type."

