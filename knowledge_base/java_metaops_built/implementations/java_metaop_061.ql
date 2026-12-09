/**
 * @name Formal parameter has an array type
 * @description Checks whether a formal parameter is declared with an array type.
 * @kind problem
 * @id java/metaop-061-array-parameter
 */

import java

from Parameter p
where p.getType() instanceof Array
select p, "Formal parameter has an array type."
