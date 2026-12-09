/**
 * @name Class directly implements Markable
 * @description Reports classes that directly implement the Markable interface.
 * @kind problem
 * @problem.severity warning
 * @id java/implemented-markable
 */
import java

from Class c, Interface i
where c.getASourceSupertype() = i and i.hasName("Markable")
select c, "This class directly implements Markable."
