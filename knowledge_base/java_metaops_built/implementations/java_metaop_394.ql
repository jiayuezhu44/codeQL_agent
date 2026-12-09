/**
 * @name Get entry CFG node of callable
 * @description Identifies the entry control-flow node of each Java method.
 * @kind problem
 * @severity recommendation
 * @id java/metaop-394
 */

import java

from ControlFlow::EntryNode entry, Method method
where entry.getEnclosingCallable() = method
select entry, "Entry CFG node of callable " + method.getName()
