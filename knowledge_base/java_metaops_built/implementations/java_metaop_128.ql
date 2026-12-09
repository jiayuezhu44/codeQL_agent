/**
 * @name Byte-typed field
 * @description Finds fields declared with primitive byte type.
 * @kind problem
 * @id java_metaop_128
 */
import java

from FieldDeclaration field, PrimitiveType type
where field.getTypeAccess().(TypeAccess).getType() = type and type.hasName("byte")
select field, "This field is declared with primitive byte type."
