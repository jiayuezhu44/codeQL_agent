/**
 * @name Enum constant with constructor arguments
 * @description Finds enum constants declared with one or more arguments.
 * @kind problem
 * @id java_metaop_320
 */

import java

from EnumConstant constant, Argument argument
where argument = constant.getInitializer().getAChildExpr*()
select constant, "Enum constant supplies a constructor argument."
