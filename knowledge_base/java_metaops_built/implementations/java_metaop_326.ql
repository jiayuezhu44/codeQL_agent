/**
 * @name String array type
 * @description Checks whether an array type has String as its component type.
 * @kind problem
 * @id java/string-array-type
 */
import java

from ArrayTypeAccess a, TypeAccess c
where a.getComponentName() = c and c.getType().hasName("String")
select a, "Array has String component type."
