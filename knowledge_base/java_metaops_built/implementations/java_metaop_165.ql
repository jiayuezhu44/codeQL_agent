/**
 * @name Local variable declaration has an initializer
 * @description Checks whether a local variable is initialized in its declaration.
 * @kind problem
 * @id java_metaop_165
 */
import java

from LocalVariableDecl variable
where exists(Expr initializer | initializer = variable.getInitializer())
select variable, "Local variable is initialized in its declaration."
