/**
 * @name Get package containing enum
 * @description Reports the package name containing each enum declaration in demo.
 * @kind problem
 * @problem.severity recommendation
 * @id java/java-metaop-315
 */

import java

from EnumType e
where e.getPackage().getName() = "demo"
select e, e.getPackage().getName()
