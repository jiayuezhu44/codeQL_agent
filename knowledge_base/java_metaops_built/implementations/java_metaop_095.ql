/**
 * @name Package-private constructor
 * @description Identifies explicitly declared constructors with no access modifier.
 * @kind problem
 * @id java_metaop_095
 */

import java

from Constructor c
where not c.isPublic() and not c.isProtected() and not c.isPrivate()
select c, "This constructor has package-private access."
