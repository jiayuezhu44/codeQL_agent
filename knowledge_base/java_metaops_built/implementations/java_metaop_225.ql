/**
 * @name Argument zero has String type
 * @description Finds calls to f whose first argument has type java.lang.String.
 * @kind problem
 * @id java_metaop_225
 */
import java

from MethodCall call, Expr arg
where call.getMethod().getName() = "f" and
  arg = call.getArgument(0) and
  arg.getType() instanceof Class and
  arg.getType().(Class).hasQualifiedName("java.lang", "String")
select arg, "First argument to f has type java.lang.String."
