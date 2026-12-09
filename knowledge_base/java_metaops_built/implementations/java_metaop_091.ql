/**
 * @name Get Target constructor declaration
 * @description Finds explicitly declared constructors of the class Target.
 * @kind problem
 * @id java_metaop_091
 */
import java

from Constructor c, Class t
where c.getDeclaringType() = t and t.hasName("Target")
select c, "Constructor declared in class Target."
