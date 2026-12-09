/**
 * @name Long field declaration
 * @description Identifies fields declared with the primitive long type.
 * @kind problem
 * @id java/long-field-declaration
 * @problem.severity warning
 */

import java

from FieldDeclaration field
where
  field.getTypeAccess().getType() instanceof PrimitiveType and
  field.getTypeAccess().getType().(PrimitiveType).hasName("long")
select field, "Field is declared with type long."
