/**
 * @name Access to double variable
 * @description Checks whether the accessed variable is of primitive double type.
 * @kind problem
 * @id java_metaop_183
 */
import java

from VarAccess access
where access.getVariable().getType() instanceof PrimitiveType and access.getVariable().getType().(PrimitiveType).hasName("double")
select access, "Access to a variable of primitive double type."

