/**
 * @id java_metaop_325
 * @kind problem
 * @severity recommendation
 */
import java

from ArrayCreationExpr creation, Expr length, CompileTimeConstantExpr constant
where
  creation.getDimension(0) = length and
  not exists(creation.getDimension(1)) and
  length = constant and
  constant.getIntValue() = 3
select length, "One-dimensional array length is 3."
