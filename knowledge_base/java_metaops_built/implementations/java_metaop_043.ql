/**
 * @name Default package-private method
 * @description Detects methods with no explicit public, protected, or private modifier.
 * @kind problem
 * @id java_metaop_043
 * @severity recommendation
 */

import java

from Method method
where not method.isPublic() and not method.isProtected() and not method.isPrivate()
select method, "This method has package-private visibility."
