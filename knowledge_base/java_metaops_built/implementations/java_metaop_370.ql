/**
 * @name Get one overriding method
 * @description Finds methods that override a declaration in a supertype.
 * @kind problem
 * @id java_metaop_370
 */

import java

from Method overriding, Method overridden
where overriding.overridesOrInstantiates(overridden) and overriding != overridden
select overriding, "This method overrides a method in a supertype."
