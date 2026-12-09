/**
 * @name Access to a package-private field
 * @description Accesses a field with package-private visibility.
 * @kind problem
 * @problem.severity warning
 * @id java/package-private-field-access
 */

import java

from FieldRead read
where
  not read.getField().isPublic() and
  not read.getField().isProtected() and
  not read.getField().isPrivate()
select read, "Access to a package-private field."
