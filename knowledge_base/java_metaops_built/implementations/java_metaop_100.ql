/**
 * @name Constructor declares IOException
 * @description Finds constructors whose throws clause includes java.io.IOException.
 * @kind problem
 * @id java_metaop_100
 */

import java

from Constructor c, Exception e
where e = c.getAnException() and e.getType().hasQualifiedName("java.io", "IOException")
select c, "Constructor declares IOException."
