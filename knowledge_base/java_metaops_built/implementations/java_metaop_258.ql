/**
 * @name Switch case label with value one
 * @description Finds an integer-valued switch case label whose value is 1.
 * @kind problem
 * @id java_metaop_258
 */
import java

from ConstCase c, IntegerLiteral e
where c.getValue() = e and e.getValue() = "1"
select e, "This switch case label has integer value 1."
