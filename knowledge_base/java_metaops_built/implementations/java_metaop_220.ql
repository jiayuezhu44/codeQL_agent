/**
 * @name Called method is public
 * @description Check whether the called method is public.
 * @kind problem
 * @id java/called-method-public
 * @problem.severity recommendation
 */
import java

from MethodCall call
where call.getMethod().isPublic()
select call, "The called method is public."
