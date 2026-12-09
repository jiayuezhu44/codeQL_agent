/**
 * @name Get an argument of called method
 * @description Reports each argument supplied to a method call.
 * @kind problem
 * @id java/metaop/224
 * @problem.severity warning
 */
import java

from VirtualMethodCall call, Expr argument
where argument = call.getAnArgument()
select argument, "Argument supplied to a method call"
