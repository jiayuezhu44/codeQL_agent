/**
 * @name Get SSA definition for implicit initialization
 * @description Reports the implicit entry SSA definition of a selected field in a callable.
 * @kind problem
 * @id java_metaop_442
 */
import java
import semmle.code.java.dataflow.SSA

from SsaImplicitEntryDefinition def, SsaSourceField sourceField, InstanceField field
where
  def.getSourceVariable() = sourceField and
  sourceField.getField() = field
select def, "Implicit SSA definition of field " + field.getName() + " at callable entry."
