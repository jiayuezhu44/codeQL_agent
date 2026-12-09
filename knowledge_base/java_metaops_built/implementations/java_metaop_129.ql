/**
 * @name Fields declared as short
 * @description Check whether a field is declared with primitive type short.
 * @kind problem
 * @id java/metaop-129
 * @severity recommendation
 */
import java

from FieldDeclaration field, TypeAccess type
where field.getTypeAccess() = type and
  type.getType() instanceof PrimitiveType and
  type.getType().(PrimitiveType).hasName("short")
select field, "Field is declared with type short."
