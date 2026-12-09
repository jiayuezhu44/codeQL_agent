/**
 * @name Volatile field
 * @description Check whether field is volatile
 * @kind problem
 * @id java_metaop_565
 */
import java

from Field f
where f.isVolatile()
select f, "This field is declared volatile."
