/**
 * @name Private class declaration
 * @description Identifies class declarations with a private access modifier.
 * @kind problem
 * @problem.severity recommendation
 * @id java/metaop_008
 */
import java

from Class c
where c.isPrivate()
select c, "This class is private."
