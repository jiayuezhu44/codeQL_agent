/**
 * @name Class extends Base
 * @description Reports classes that directly extend a class named Base.
 * @kind problem
 * @id java_metaop_014
 */
import java

from Class c, ClassOrInterface base
where c.getASupertype() = base and base.getName() = "Base"
select c, "This class directly extends Base."

