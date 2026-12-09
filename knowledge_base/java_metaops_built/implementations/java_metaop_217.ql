/**
 * @name Calls to enum-returning methods
 * @description Finds method calls whose resolved target declares an enum return type.
 * @kind problem
 * @problem.severity warning
 * @id java/metaop-217
 */

import java

from MethodCall call, Method target, EnumType enumType
where target = call.getMethod() and enumType = target.getReturnType()
select call, "Call to a method that returns an enum type."
