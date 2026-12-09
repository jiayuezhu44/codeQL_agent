/**
 * @name Get enclosing callable of constructor call
 * @description Identifies the callable containing each class instance creation expression.
 * @kind problem
 * @id java/enclosing-callable-of-constructor-call
 * @problem.severity recommendation
 */

import java

from ClassInstanceExpr creation, Callable callable
where callable = creation.getEnclosingCallable()
select creation, "Constructor call is enclosed by callable " + callable.getName()
