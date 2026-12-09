/**
 * @name Get the value of a char literal
 * @description Retrieves the value of a character literal initializing a char field.
 * @kind problem
 * @id java_metaop_353
 */
import java

from FieldDeclaration declaration, Field field, CharacterLiteral literal
where
  field = declaration.getAField() and
  declaration.getTypeAccess().(TypeAccess).getType() instanceof PrimitiveType and
  declaration.getTypeAccess().(TypeAccess).getType().(PrimitiveType).hasName("char") and
  literal = field.getInitializer() and
  literal.getValue() = "a"
select literal, literal.getValue()
