/**
 * @name Interface package
 * @description Gets the name of the package where an interface is declared.
 * @kind problem
 * @id java_metaop_035
 */
import java

from Interface i
where i.getPackage().getName() = "demo"
select i, i.getPackage().getName()
