/**
 * @name Classes with an explicit superclass
 * @description Identifies class declarations that explicitly extend a superclass.
 * @kind problem
 * @id java_metaop_013
 */
import java

from Class c, RefType supertype
where c.getASourceSupertype() = supertype and supertype.getName() != "Object"
select c, "This class explicitly extends a superclass."
