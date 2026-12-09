/**
 * @name Protected field
 * @description Check whether the field is protected.
 * @id java/protected-field
 * @kind problem
 * @problem.severity warning
 */
import java

from Field f
where f.isProtected() and exists(f.getDeclaration())
select f.getDeclaration(), "Field is protected."
