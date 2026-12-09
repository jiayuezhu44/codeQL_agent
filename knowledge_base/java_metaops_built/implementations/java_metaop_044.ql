/**
 * @name Protected method
 * @description Check whether the method is protected.
 * @kind problem
 * @problem.severity recommendation
 * @id java/protected-method
 */

import java

from Method method
where method.isProtected()
select method, "This method is protected."

