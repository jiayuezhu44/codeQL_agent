/**
 * @name Get the operand of a cast expression
 * @description Reports the target operand reference a when it is directly converted by a Java cast.
 * @kind problem
 * @severity warning
 * @id java/metaop282
 */

import java

from CastExpr cast, VarRead operand
where operand = cast.getExpr() and operand.toString() = "a"
select operand, "This expression is the operand of a cast." 

