/**
 * @name Boxed primitive argument
 * @description Checks whether a call argument has a boxed primitive type.
 * @kind problem
 * @problem.severity warning
 * @id java/metaop-235
 */

import java

from Argument arg
where arg.getType() instanceof BoxedType
select arg, "Argument has a boxed primitive type."
