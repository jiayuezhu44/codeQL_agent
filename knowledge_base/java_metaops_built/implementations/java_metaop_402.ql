/**
 * @name Return enclosing callable
 * @description Gets the callable containing a return statement.
 * @kind problem
 * @id java/return-enclosing-callable
 * @problem.severity recommendation
 */
import java

from ReturnStmt ret, Callable callable
where ret.getEnclosingCallable() = callable and callable.getName() = "m"
select ret, "Return is contained in callable " + callable.getName()
