/**
 * @name Access to volatile field
 * @description Reports accesses to fields declared volatile.
 * @kind problem
 * @id java_metaop_196
 */
import java

from FieldAccess access
where access.getField().isVolatile()
select access, "Access to volatile field."
