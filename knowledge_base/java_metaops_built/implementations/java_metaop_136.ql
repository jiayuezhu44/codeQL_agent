/**
 * @name Field has array type
 * @description Identifies fields declared with an array type.
 * @kind problem
 * @problem.severity warning
 * @id java/field-array-type
 */

import java

from FieldDeclaration field
where field.getTypeAccess() instanceof ArrayTypeAccess
select field, "Field is declared with an array type."
