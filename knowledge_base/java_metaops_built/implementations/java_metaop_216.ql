/**
 * @name Calls to methods returning arrays
 * @description Reports calls whose resolved target method declares an array return type.
 * @kind problem
 * @id java_metaop_216
 */

import java

from MethodCall call
where call.getMethod().getReturnType() instanceof Array
select call, "This method call targets a method that returns an array."
