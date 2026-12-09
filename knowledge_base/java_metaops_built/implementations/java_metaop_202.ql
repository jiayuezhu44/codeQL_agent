/**
 * @name Access to a protected field
 * @description Reports accesses to fields declared protected.
 * @kind problem
 * @id java_metaop_202
 */
import java

from FieldRead access, Field field
where
  field = access.getField() and
  field.isProtected()
select access, "Access to protected field."
