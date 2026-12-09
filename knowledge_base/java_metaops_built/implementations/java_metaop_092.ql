/**
 * @name Get constructor Javadoc
 * @description Gets the Javadoc comment of a constructor declared by Target.
 * @id java/get-target-constructor-javadoc
 * @kind problem
 * @problem.severity recommendation
 */
import java

from Constructor c
where c.getDeclaringType().getName() = "Target" and
  c.fromSource()
select c, "Constructor Javadoc: " + c.getDoc().getJavadoc().toString()
