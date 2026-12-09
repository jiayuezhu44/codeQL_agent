/**
 * @name Double literal
 * @description Reports numeric literals that are double literals.
 * @kind problem
 * @id java_metaop_347
 */
import java

from DoubleLiteral literal
select literal, "Double literal"
