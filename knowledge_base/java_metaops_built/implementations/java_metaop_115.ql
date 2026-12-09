/**
 * @name Get field Javadoc comment
 * @description Identifies fields and retrieves their attached Javadoc comment.
 * @kind problem
 * @id java_metaop_115
 */

import java

from Documentable d
where d instanceof Field and exists(d.getJavadoc())
select d, "Field Javadoc: " + d.getJavadoc().toString()
