/**
 * @name Interface declares a superinterface
 * @description Detects interfaces that explicitly extend another interface.
 * @kind problem
 * @problem.severity recommendation
 * @id java/interface-declares-superinterface
 */

import java

from Interface target
where exists(target.getASupertype()) and
  not target.getASupertype().hasName("Object")
select target, "This interface declares a superinterface."

