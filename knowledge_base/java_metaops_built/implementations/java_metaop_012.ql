/**
 * @name Static nested Target class
 * @description Identifies nested classes named Target that are static.
 * @kind problem
 * @id java_metaop_012
 */

import java

from NestedClass target
where target.hasName("Target") and target.isStatic()
select target, "This nested class is static."
