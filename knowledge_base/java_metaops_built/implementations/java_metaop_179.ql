/**
 * @name Access to short variables
 * @description Reports accesses to variables declared with primitive type short.
 * @kind problem
 * @id java_metaop_179
 */
import java

from VarAccess access
where access.getVariable().getType() instanceof PrimitiveType and
  access.getVariable().getType().(PrimitiveType).hasName("short")
select access, "Access to a short variable."
