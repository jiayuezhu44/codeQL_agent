/**
 * @name Fields with class type
 * @description Identifies fields whose declared type is Widget.
 * @kind problem
 * @id java_metaop_135
 */
import java

from Field f
where f.getType().hasName("Widget")
select f, "Field has class type."
