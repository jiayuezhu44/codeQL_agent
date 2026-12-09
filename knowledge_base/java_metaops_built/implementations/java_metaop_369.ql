/**
 * @name Method overrides another method
 * @description Identifies a method declaration that overrides an inherited method.
 * @kind problem
 * @problem.severity warning
 * @id java/metaop-369
 */

import java

from Method overriding, Method overridden
where overriding.overrides(overridden)
select overriding, "This method overrides an inherited method."
