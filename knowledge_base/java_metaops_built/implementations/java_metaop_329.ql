/**
 * @name Check whether the array is byte type
 * @description Identifies declarations of arrays whose component type is primitive byte.
 * @kind problem
 * @id java_metaop_329
 */
import java

from ArrayTypeAccess arrayType, TypeAccess component
where
  arrayType.getComponentName() = component and
  component.getType().getName() = "byte"
select arrayType, "Array has primitive byte component type."
