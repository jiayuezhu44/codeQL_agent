/**
 * @name Int array declaration
 * @description Finds declarations of arrays whose component type is int.
 * @kind problem
 * @id java/java_metaop_331
 * @problem.severity warning
 */
import java

from ArrayTypeAccess arrayType
where arrayType.getComponentName().toString() = "int"
select arrayType, "Array component type is int."
