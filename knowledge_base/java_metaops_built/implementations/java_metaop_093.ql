/**
 * @name Private constructor
 * @description Check whether a constructor is private.
 * @kind problem
 * @id java/private-constructor
 * @problem.severity warning
 */

import java

from Constructor c
where c.hasModifier("private")
select c, "This constructor is private."
