/**
 * @name Get caller callable of a call site
 * @description Reports the callable containing the call to b().
 * @kind problem
 * @id java/metaop/caller-callable
 * @problem.severity recommendation
 */

import java

from Call call, Callable caller
where call.getCaller() = caller and caller.getName() = "a"
select caller, "Caller of this call site"
