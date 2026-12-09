/**
 * @name Float argument
 * @description Checks whether an invocation argument has primitive float type.
 * @kind problem
 * @problem.severity warning
 * @id java/float-argument
 */

import java

from Argument arg
where arg.getType() instanceof PrimitiveType and arg.getType().getName() = "float"
select arg, "Argument has primitive float type."

