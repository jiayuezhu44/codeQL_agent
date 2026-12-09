/**
 * @name Boolean array declaration
 * @description Reports declarations of arrays whose component type is primitive boolean.
 * @kind problem
 * @id java_metaop_327
 */
import java

from Field f, Array a
where f.getType() = a and a.getComponentType() instanceof BooleanType
select f, "Boolean array declaration"
