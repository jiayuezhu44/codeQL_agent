/**
 * @name Package of Target record
 * @description Gets the name of the package where the Target record is located.
 * @kind problem
 * @id java_metaop_306
 * @problem.severity recommendation
 */

import java

from Record r, Package p
where
  r.getName() = "Target" and
  p = r.getPackage() and
  p.getName() = "demo"
select r, p.getName()
