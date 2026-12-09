/**
 * @name Callable declares IOException
 * @description Finds callable declarations whose throws clause includes java.io.IOException.
 * @kind problem
 * @id java_metaop_099
 */
import java

from Callable c
where exists(RefType t |
  t = c.getAThrownExceptionType() and
  t.hasQualifiedName("java.io", "IOException")
)
select c, "Callable declares IOException"

