/**
 * @name Get one direct supertype
 * @description Reports a class and its direct declared superclass.
 * @kind problem
 * @id java/metaop/372
 * @problem.severity recommendation
 */
import java

from Class child, RefType parent
where child.getASupertype() = parent
select parent, "Direct superclass of " + child.getName()
