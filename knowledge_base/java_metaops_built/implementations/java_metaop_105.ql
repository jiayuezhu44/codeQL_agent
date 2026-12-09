/**
 * @name Check whether the method is static
 * @description Finds Java methods declared with the static modifier.
 * @kind problem
 * @id java/has-static-method
 * @problem.severity recommendation
 */

import java

from Method m
where m.isStatic()
select m, "This method is static."
