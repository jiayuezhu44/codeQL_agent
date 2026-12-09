/**
 * @name Interface extends another interface
 * @description Finds interfaces that directly extend at least one interface.
 * @kind problem
 * @id java_metaop_034
 */
import java

from Interface i, Interface supertype
where i.getASourceSupertype() = supertype
select i, "This interface directly extends another interface."
