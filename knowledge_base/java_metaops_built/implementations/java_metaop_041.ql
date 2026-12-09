/**
 * @name Private method
 * @description Checks whether a method is declared private.
 * @kind problem
 * @problem.severity warning
 * @id java/java_metaop_041
 */

import java

from Method m
where m.isPrivate()
select m, "Method is private."

