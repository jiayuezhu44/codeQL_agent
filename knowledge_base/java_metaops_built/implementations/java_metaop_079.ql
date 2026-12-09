/**
 * @name Method returns primitive double
 * @description Finds methods whose declared return type is primitive double.
 * @kind problem
 * @id java_metaop_079
 */

import java

from Method m
where m.getReturnType().(PrimitiveType).hasName("double")
select m, "Method has a double return type."

