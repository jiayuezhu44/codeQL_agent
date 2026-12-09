/**
 * @name Access to a String variable
 * @description Reports accesses to variables declared with type java.lang.String.
 * @kind problem
 * @id java_metaop_175
 */
import java

from VarAccess access, RefType type
where
  type = access.getVariable().getType() and
  type.getQualifiedName() = "java.lang.String"
select access, "Access to a String variable."
