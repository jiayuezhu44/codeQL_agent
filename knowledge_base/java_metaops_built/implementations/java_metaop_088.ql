/**
 * @name Get a declared annotation of method
 * @description Gets a declared annotation of a callable.
 * @kind problem
 * @id java_metaop_088
 */

import java

from Callable c
where c.hasDeclaredAnnotation()
select c, "This callable has a declared annotation."
