/**
 * @name Synchronized method
 * @description Checks whether a method declaration has the synchronized modifier.
 * @kind problem
 * @problem.severity recommendation
 * @id java/synchronized-method
 */

import java

from Method m
where m.isSynchronized()
select m, "Method is synchronized."
