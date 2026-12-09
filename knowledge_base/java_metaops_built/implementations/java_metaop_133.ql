/**
 * @name Fields declared as double
 * @description Identifies fields whose declared type is the primitive double type.
 * @kind problem
 * @id java/metaop-133
 */
import java

from FieldDeclaration field, TypeAccess type
where field.getTypeAccess() = type and type.getType().(PrimitiveType).hasName("double")
select field, "Field is declared as double."
