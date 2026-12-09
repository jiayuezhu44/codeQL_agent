/**
 * @name Interface method implementation
 * @description Detects methods that implement an interface method.
 * @kind problem
 * @id java_metaop_377
 */
import java

from Method implementation, Method interfaceMethod
where interfaceMethod.getDeclaringType() instanceof Interface and
  interfaceMethod.getAPossibleImplementation() = implementation
select implementation, "This method implements an interface method."
