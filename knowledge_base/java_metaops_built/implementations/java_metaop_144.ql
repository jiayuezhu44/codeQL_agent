/**
 * @name Field initialized from another field
 * @description Checks whether a field is initialized to another field's value.
 * @kind problem
 * @problem.severity warning
 * @id java/field-initialized-from-field
 */
import java

from FieldDeclaration declaration, Field initialized, FieldRead read, Field source
where
  declaration.getAField() = initialized and
  initialized.getInitializer() = read and
  read.getField() = source and
  source != initialized
select declaration, "Field is initialized from another field's value."
