/**
 * @name Package-private interface
 * @description Detects interface declarations without an explicit access modifier.
 * @kind problem
 * @id java_metaop_030
 */

import java

from Interface i
where not i.hasModifier("public") and not i.hasModifier("protected") and not i.hasModifier("private")
select i, "Interface is package-private by default."
