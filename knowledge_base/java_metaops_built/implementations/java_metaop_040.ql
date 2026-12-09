/**
 * @name Abstract method
 * @description Check whether the method is abstract.
 * @kind problem
 * @id custom/java/abstract-method
 * @problem.severity warning
 */

import java

from Method method
where method.isAbstract()
select method, "Method is abstract."

