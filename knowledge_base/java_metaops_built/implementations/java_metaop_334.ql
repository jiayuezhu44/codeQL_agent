/**
 * @name Double array declarations
 * @description Finds declarations of arrays whose element type is primitive double.
 * @kind problem
 * @id java_metaop_334
 */
import java

from Field f
where f.getType() instanceof Array and
  f.getType().(Array).getElementType() instanceof PrimitiveType and
  f.getType().(Array).getElementType().(PrimitiveType).hasName("double")
select f, "Array declaration has primitive double elements."

