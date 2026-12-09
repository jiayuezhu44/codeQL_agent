/**
 * @name Final class
 * @description Identifies class declarations that are final.
 * @kind problem
 * @id java_metaop_011
 */

import java

from Class c
where c.isFinal()
select c, "This class is final."

