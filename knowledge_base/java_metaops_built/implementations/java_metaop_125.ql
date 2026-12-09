/**
 * @name String fields
 * @description Identifies fields declared with the String type.
 * @kind problem
 * @problem.severity recommendation
 * @id java/string-field
 */
import java

from FieldDeclaration declaration, Expr typeAccess
where
  declaration.getTypeAccess() = typeAccess and
  typeAccess.toString() = "String"
select declaration, "Field is declared as String."
