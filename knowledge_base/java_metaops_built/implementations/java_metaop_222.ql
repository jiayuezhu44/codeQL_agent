/**
 * @name Calls to static methods
 * @description Checks whether the called method is static.
 * @kind problem
 * @id java_metaop_222
 */
import java

from StaticMethodCall call
select call, "The called method is static."
