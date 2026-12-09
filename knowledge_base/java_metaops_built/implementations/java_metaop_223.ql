/**
 * @name Calls with two explicit arguments
 * @description Finds method calls that provide exactly two explicit arguments.
 * @kind problem
 * @problem.severity warning
 * @id java/metaop/223
 */

import java

from MethodCall call
where call.getNumArgument() = 2
select call, "This method call has exactly two explicit arguments."
