/**
 * @name Method directly calls another method
 * @description Reports a call expression when its enclosing method directly calls the resolved target method.
 * @kind problem
 * @id java_metaop_360
 */

import java

from Call call, Method caller, Method callee
where
  call.getCaller() = caller and
  call.getCallee() = callee
select call, "This method directly calls $@.", callee, callee.getName()

