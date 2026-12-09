/**
 * @name Field access reads value
 * @description Reports field accesses that read the referenced field's value.
 * @kind problem
 * @id java_metaop_190
 */
import java

from FieldRead access
select access, "This field access reads the field's value."
