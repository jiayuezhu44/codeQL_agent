/**
 * @name Method reference target declaration
 * @description Gets the declaration referenced by a Java method reference.
 * @kind problem
 * @id java/metaop-250
 */
import java

from MemberRefExpr ref, Callable target
where target = ref.getReferencedCallable()
select target, "Method declaration referenced here."
