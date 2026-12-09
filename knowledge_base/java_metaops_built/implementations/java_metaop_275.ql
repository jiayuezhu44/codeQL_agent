/**
 * @name Local variable initialized with String constructor
 * @description Finds local variables directly initialized with new java.lang.String(...).
 * @kind problem
 * @id java_metaop_275
 */
import java

from LocalVariableDecl decl, NewClassExpr creation
where decl.getInitializer() = creation and
  creation.getConstructedType().hasQualifiedName("java.lang", "String")
select creation, "Local variable is initialized with a new java.lang.String instance."
