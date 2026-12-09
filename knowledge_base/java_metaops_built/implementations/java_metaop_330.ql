/**
 * @name Short array declaration
 * @description Checks whether an array declaration has short component type.
 * @kind problem
 * @id java/short-array-declaration
 */
import java

from ArrayTypeAccess arrayType, FieldDeclaration field
where
  arrayType.getComponentName().toString() = "short" and
  field.getTypeAccess() = arrayType
select field, "Array has short component type."
