/**
 * @name Get first formal parameter named p
 * @description Finds a method whose first formal parameter is named p.
 * @id java/metaop-046
 * @kind problem
 * @problem.severity recommendation
 */
import java

from Method m, Parameter p
where p = m.getParameter(0) and p.getName() = "p"
select p, "First formal parameter of method $@ is named p.", m, m.getName()
