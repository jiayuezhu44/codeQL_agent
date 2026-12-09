/**
 * @name Get a declared thrown exception type
 * @description Reports each exception type explicitly declared by a callable.
 * @kind problem
 * @id java_metaop_543
 * @problem.severity recommendation
 */

import java

from Callable c, Exception exception
where exception = c.getAnException()
select exception, "Declared exception type of callable " + c.getName()

