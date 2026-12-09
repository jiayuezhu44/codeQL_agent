/**
 * @name Get interface name
 * @description Reports each interface declaration and its name.
 * @kind problem
 * @id java_metaop_021
 */
import java

from Interface i
select i, i.getName()
