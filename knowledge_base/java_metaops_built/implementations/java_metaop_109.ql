/**
 * @kind problem
 * @problem.severity recommendation
 * @id java/metaop-109
 * @name Overridden method declaration
 * @description Reports a method declaration that is overridden by a method in a subtype.
 */

import java

from Method base, Method child
where child.overrides(base)
select base, "This method is overridden by a method in a subtype."
