/**
 * @name Boxed primitive array type
 * @description Detects array type declarations with a boxed primitive component type.
 * @kind problem
 * @id java_metaop_335
 */
import java

from ArrayTypeAccess arrayType, TypeAccess component, BoxedType boxed
where
  component = arrayType.getComponentName() and
  boxed = component.getType()
select arrayType, "Array has a boxed primitive component type."
