/**
 * @id java_metaop_557
 * @kind problem
 * @severity recommendation
 */
import java

from Field f, NewClassExpr n, RefType t, RefType parent
where
  f.getName() = "e" and
  n = f.getInitializer() and
  t = n.getConstructedType() and
  parent = t.getASupertype() and
  parent.hasQualifiedName("java.lang", "Exception")
select f, "Field e is initialized with a type whose direct superclass is java.lang.Exception."
