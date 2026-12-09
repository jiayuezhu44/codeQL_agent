/**
 * @name Field is initialized in its declaration
 * @description Reports fields that have an initializer in their declaration.
 * @kind problem
 * @id java/field-initialized
 * @problem.severity recommendation
 */

import java

from Field f, Expr init
where init = f.getInitializer()
select f, "This field is initialized in its declaration."
