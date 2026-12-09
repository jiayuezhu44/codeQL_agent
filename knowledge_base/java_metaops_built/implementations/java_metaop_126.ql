/**
 * @name Field has boolean type
 * @description Identifies fields declared with the primitive boolean type.
 * @kind problem
 * @id java_metaop_126
 */
import java

from FieldDeclaration field
where field.getTypeAccess().getType().hasName("boolean")
select field, "Field is declared with primitive boolean type."
