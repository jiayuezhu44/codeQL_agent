/**
 * @id java/metaop/314
 * @kind problem
 * @problem.severity warning
 */
import java

from EnumType e, Javadoc j
where e.getDoc().getJavadoc() = j
select e, "Enum Javadoc: " + j.toString()
