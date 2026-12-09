/**
 * @name Callable declares IOException
 * @description Finds callable declarations whose throws clause includes java.io.IOException.
 * @kind problem
 * @problem.severity warning
 * @id java/declares-ioexception
 */
import java

from Callable c, RefType t
where
  t = c.getAThrownExceptionType() and
  t.hasQualifiedName("java.io", "IOException")
select c, "This callable declares IOException in its throws clause."
