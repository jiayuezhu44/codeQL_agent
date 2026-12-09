/**
 * @id java_metaop_337
 * @kind problem
 * @problem.severity warning
 * @name Array has enum component type
 * @description Detects arrays whose component type is an enum.
 */
import java

from Field f, Array a
where
  a = f.getType() and
  a.getComponentType() instanceof EnumType
select f, "Array field has an enum component type."
