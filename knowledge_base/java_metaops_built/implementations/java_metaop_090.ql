/**
 * @name Get constructor name
 * @description Finds constructors declared by a class named Target.
 * @kind problem
 * @id java_metaop_090
 */
import java

from Constructor c, Class cl
where c.getDeclaringType() = cl and cl.getName() = "Target"
select c, "Constructor declared by Target"
