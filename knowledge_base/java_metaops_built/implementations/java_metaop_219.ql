/**
 * @name Calls to private methods
 * @description Checks whether the called method is private.
 * @kind problem
 * @id java_metaop_219
 */
import java

from MethodCall call
where call.getMethod().isPrivate()
select call, "Call targets a private method."
