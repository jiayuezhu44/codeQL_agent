/**
 * @name Synchronized method
 * @description Checks whether a method declaration has the synchronized modifier.
 * @kind problem
 * @id java_metaop_104
 */

import java

from Method method
where method.isSynchronized()
select method, "This method is synchronized."
