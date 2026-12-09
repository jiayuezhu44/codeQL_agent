/**
 * @name Protected interface declaration
 * @description Checks whether an interface is explicitly declared protected.
 * @kind problem
 * @id java/java_metaop_029
 * @problem.severity warning
 */
import java

from Interface i
where i.getAModifier().getName() = "protected"
select i, "This interface is protected."
