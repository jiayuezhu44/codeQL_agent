/**
 * @name Double argument
 * @description Checks whether an argument has primitive double type.
 * @kind problem
 * @id java/double-argument
 * @problem.severity warning
 */
import java

from Argument arg
where arg.getType() instanceof PrimitiveType and
  arg.getType().(PrimitiveType).getName() = "double"
select arg, "Argument has primitive double type."
