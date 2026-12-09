/**
 * @name Abstract class declaration
 * @description Reports class declarations that are abstract.
 * @kind problem
 * @problem.severity warning
 * @id java/abstract-class-declaration
 */
import java

from Class c
where c.isAbstract()
select c, "This class is abstract."

