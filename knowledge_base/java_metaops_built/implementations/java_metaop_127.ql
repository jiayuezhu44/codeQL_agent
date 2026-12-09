/**
 * @id java_metaop_127
 * @name Fields of char type
 * @description Check whether a field is of type char.
 * @kind problem
 */
import java

from FieldDeclaration field
where field.getTypeAccess().getType().hasName("char")
select field, "Field has type char."
