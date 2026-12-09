/**
 * @name Check whether the class is an interface
 * @description Reports interface declarations.
 * @kind problem
 * @id java/interface-declaration
 * @severity recommendation
 */

import java

from Interface i
select i, "This type declaration is an interface."
