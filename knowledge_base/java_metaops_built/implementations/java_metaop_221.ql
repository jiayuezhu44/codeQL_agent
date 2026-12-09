/**
 * @name Call to a protected method
 * @description Reports calls whose resolved method target is declared protected.
 * @kind problem
 * @id java/java_metaop_221
 * @problem.severity warning
 */

import java

from VirtualMethodCall call, Method target
where
  target = call.getMethod() and
  target.isProtected()
select call, "Call to protected method."
