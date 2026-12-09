/**
 * @name Primitive value preserved through boxing and unboxing
 * @description Detects a primitive value that flows through a corresponding boxed local variable and back into a primitive local variable.
 * @kind problem
 * @problem.severity warning
 * @precision medium
 * @id java/metaop-486
 */

import java

from
  LocalVariableDeclExpr sourceDecl, LocalVariableDeclExpr boxedDecl,
  LocalVariableDeclExpr destinationDecl, Expr sourceRead, Expr boxedRead
where
  sourceDecl.getType() instanceof PrimitiveType and
  boxedDecl.getType() instanceof BoxedType and
  destinationDecl.getType() instanceof PrimitiveType and
  boxedDecl.getType().(BoxedType).getPrimitiveType() = sourceDecl.getType() and
  destinationDecl.getType() = sourceDecl.getType() and
  sourceRead = sourceDecl.getAnAccess() and
  sourceRead instanceof VarRead and
  boxedRead = boxedDecl.getAnAccess() and
  boxedRead instanceof VarRead and
  boxedDecl.getInit() = sourceRead and
  destinationDecl.getInit() = boxedRead and
  sourceRead.getType() = sourceDecl.getType() and
  boxedRead.getType() = boxedDecl.getType() and
  destinationDecl.getInit().getType() = boxedDecl.getType()
select destinationDecl,
  "Primitive value flows through boxing in '" + boxedDecl.getName() +
    "' and unboxing into this destination."
