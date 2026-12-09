/**
 * @name Constructors with formal parameters
 * @description Reports constructors that declare at least one formal parameter.
 * @kind problem
 * @id java_metaop_098
 */

import java

from Constructor c
where c.getNumberOfParameters() > 0
select c, "This constructor declares one or more formal parameters."

