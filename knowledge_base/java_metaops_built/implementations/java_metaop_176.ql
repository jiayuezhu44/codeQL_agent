/**
 * @name Access to boolean variable
 * @description Checks whether an accessed variable has primitive boolean type.
 * @kind problem
 * @problem.severity warning
 * @id java/metaop/176
 */
import java

from VarRead access
where access.getVariable().getType() instanceof PrimitiveType and
  access.getVariable().getType().(PrimitiveType).getName() = "boolean"
select access, "Access to a boolean variable."

