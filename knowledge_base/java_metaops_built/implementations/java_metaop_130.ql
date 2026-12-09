/**
 * @name Fields declared as int
 * @description Identifies fields whose declared type is the primitive int type.
 * @kind problem
 * @id java_metaop_130
 */

import java

from Field f
where f.getType().(PrimitiveType).hasName("int")
select f, "Field is declared as int."
