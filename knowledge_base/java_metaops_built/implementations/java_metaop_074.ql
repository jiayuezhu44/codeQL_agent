/**
 * @name Method returns byte
 * @description Finds methods whose declared return type is the primitive byte type.
 * @kind problem
 * @id java_metaop_074
 */

import java

from Method m
where m.getReturnType().getName() = "byte"
select m, "Method returns byte"

