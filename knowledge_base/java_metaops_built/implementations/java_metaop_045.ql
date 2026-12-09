/**
 * @name Check whether the method is a main method
 * @description Reports Java main methods.
 * @kind problem
 * @id java_metaop_045
 */

import java

from MainMethod m
select m, "This is a main method."
