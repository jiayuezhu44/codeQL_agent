/**
 * @id java_metaop_274
 * @kind problem
 * @problem.severity warning
 */
import java

from LocalVariableDecl v, ClassInstanceExpr e
where
  e = v.getInitializer() and
  e.getTypeName().getType() instanceof RefType and
  e.getTypeName().getType().(RefType).hasQualifiedName("java.lang", "String")
select e, "Object of type java.lang.String is created here."
