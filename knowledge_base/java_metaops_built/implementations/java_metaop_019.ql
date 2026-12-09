/**
 * @name Detect non-static member class named Target
 * @description Identifies Target when declared as a non-static member class.
 * @kind problem
 * @id java_metaop_019
 */
import java

from InnerClass c
where c.getName() = "Target"
select c, "This class is an inner class."
