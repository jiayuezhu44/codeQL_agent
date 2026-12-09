/**
 * @id java/metaop-132-float-field
 * @kind problem
 * @problem.severity warning
 */
import java

from FieldDeclaration field
where field.getTypeAccess().toString() = "float"
select field, "Field has primitive float type."
