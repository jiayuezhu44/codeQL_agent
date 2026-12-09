/**
 * @name Array fields of type Widget
 * @description Finds fields declared as arrays whose element type is Widget.
 * @kind problem
 * @id java_metaop_336
 */
import java

from FieldDeclaration field, ArrayTypeAccess arrayAccess, RefType elementType
where
  field.getTypeAccess() = arrayAccess and
  arrayAccess.getType().(Array).getComponentType() = elementType and
  elementType.hasQualifiedName("", "Widget")
select field, "This field is an array whose element type is Widget."

