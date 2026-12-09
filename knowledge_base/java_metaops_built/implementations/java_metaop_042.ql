/**
 * @name Public method
 * @description Check whether the method is public.
 * @kind problem
 * @problem.severity recommendation
 * @id java/public-method-metaop-042
 */

import java

from Method method
where method.isPublic()
select method, "This method is public."
