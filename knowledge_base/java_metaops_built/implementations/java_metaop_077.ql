/**
 * @name Methods returning long
 * @description Finds methods whose declared return type is the primitive long type.
 * @kind problem
 * @id java/077/long-return-type
 * @severity recommendation
 */

import java

from Method m
where
  m.getReturnType() instanceof PrimitiveType and
  m.getReturnType().(PrimitiveType).getName() = "long"
select m, "Method returns primitive long."
