/**
 * @name Private field
 * @description Checks whether a field is declared private.
 * @kind problem
 * @problem.severity recommendation
 * @id java/metaop/116
 */

import java

from Field f
where f.isPrivate()
select f, "This field is private."

