/**
 * @name Get the dimension of array
 * @description Identifies fields whose declared array type has exactly two dimensions.
 * @kind problem
 * @id java_metaop_324
 */
import java

from Field f, Array a
where f.getType() = a and a.getDimension() = 2
select f, "This field has a two-dimensional array type."
