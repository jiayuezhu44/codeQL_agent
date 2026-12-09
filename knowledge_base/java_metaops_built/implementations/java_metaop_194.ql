/**
 * @name Read of a formal parameter
 * @description Finds reads of variables declared as formal parameters.
 * @kind problem
 * @id java_metaop_194
 */
import java

from VarRead read
where read.getVariable() instanceof Parameter
select read, "Formal parameter is read here."

