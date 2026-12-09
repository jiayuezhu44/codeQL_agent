/**
 * @name Get method Javadoc
 * @description Retrieves the Javadoc comment attached to a Java method.
 * @kind problem
 * @id java_metaop_039
 */

import java

from Method m, Documentable d
where d = m.getDoc() and exists(d.getJavadoc())
select m, "Method has Javadoc: " + d.getJavadoc().toString()
