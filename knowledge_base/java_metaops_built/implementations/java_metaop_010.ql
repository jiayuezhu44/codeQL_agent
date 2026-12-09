/**
 * @name Default package-private class
 * @description Identifies class declarations with no explicit access modifier.
 * @kind problem
 * @id java_metaop_010
 */
import java

from Class c
where not c.isPublic() and not c.isProtected() and not c.isPrivate()
select c, "Class is package-private by default."
