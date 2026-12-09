/**
 * @name Get the type of field
 * @description Reports fields declared with type int.
 * @kind problem
 * @id java_metaop_124
 */

import java

from FieldDeclaration field
where field.getTypeAccess().getType() instanceof PrimitiveType and
  field.getTypeAccess().getType().(PrimitiveType).hasName("int")
select field, "Field is declared with type int."
