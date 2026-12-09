/**
 * @name Array field with record component type
 * @description Detects fields declared as arrays whose component type is a record.
 * @kind problem
 * @id java_metaop_338
 */
import java

from FieldDeclaration field, Field f, Array arrayType, ClassOrInterface componentDecl
where
  field.getAField() = f and
  f.getType() = arrayType and
  arrayType.getComponentType() = componentDecl and
  componentDecl instanceof Record
select field, "Array field has record component type."
