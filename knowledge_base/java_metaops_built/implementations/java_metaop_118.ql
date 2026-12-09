/** @name Package-private field
 * @description Identifies fields with default package-private visibility.
 * @kind problem
 * @id java_metaop_118
 */
import java

from Field f
where not f.isPublic() and not f.isProtected() and not f.isPrivate()
select f, "Field is package-private."

