/**
 * @name Private interface
 * @description Checks whether an interface is explicitly marked private.
 * @kind problem
 * @id java_metaop_028
 */

import java

from Interface i
where i.hasModifier("private")
select i, "This interface is explicitly marked private."
