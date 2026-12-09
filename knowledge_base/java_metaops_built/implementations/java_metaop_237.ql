/**
 * @name Method call argument has array type
 * @description Reports method-call arguments whose static type is an array type.
 * @kind problem
 * @id java_metaop_237
 */

import java

from Call call, Expr arg
where
  arg = call.getArgument(_)
  and arg.getType() instanceof Array
select arg, "Argument has array type."
