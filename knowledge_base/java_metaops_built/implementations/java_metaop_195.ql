/**
 * @name Static field access
 * @description Reports accesses to the field named target when it is declared static.
 * @kind problem
 * @id java_metaop_195
 */
import java

from FieldRead access
where access.getField().isStatic() and access.getField().getName() = "target"
select access, "Access to a static field."

