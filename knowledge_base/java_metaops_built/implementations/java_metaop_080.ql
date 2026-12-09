/**
 * @name Boxed return type
 * @description Methods whose declared return type is a boxed primitive type.
 * @kind problem
 * @id java_metaop_080
 */
import java

from Method m
where m.getReturnType() instanceof BoxedType
select m, "Method returns a boxed primitive type."
