/**
 * @name Get the name of field
 * @description Reports fields named target.
 * @kind problem
 * @id java_metaop_114
 */
import java

from Field f
where f.getName() = "target"
select f, "Field name is target."
