/**
 * @id java/char-array-field
 * @kind problem
 * @problem.severity warning
 */
import java

from FieldDeclaration field, ArrayTypeAccess arrayType
where
  field.getTypeAccess() = arrayType and
  arrayType.getComponentName().(TypeAccess).getType().hasName("char")
select field, "Array has char component type"
