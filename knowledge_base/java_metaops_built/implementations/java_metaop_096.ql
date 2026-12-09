/**
 * @name Protected constructor
 * @description Checks whether a constructor is protected.
 * @kind problem
 * @id java/protected-constructor
 * @severity warning
 */

import java

from Constructor c
where c.isProtected()
select c, "This constructor is protected."
