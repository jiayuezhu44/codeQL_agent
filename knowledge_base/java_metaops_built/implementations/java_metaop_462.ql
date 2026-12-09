/**
 * @name Local constant propagation to return
 * @description Use SSA to reason about local constant propagation
 * @kind problem
 * @problem.severity recommendation
 * @id java_metaop_462
 */
import java
import semmle.code.java.dataflow.SSA

from ReturnStmt ret, LocalVariableDecl decl, IntegerLiteral one, VarAccess read,
     SsaSourceVariable source, SsaDefinition definition
where
  one.getValue() = "1" and
  decl.getInitializer() = one and
  source.getAnAccess() = read and
  source.getAnSsaVariable() = definition and
  definition.getARead() = read and
  ret.getExpr().getAChildExpr*() = read
select ret.getExpr(), "The returned value depends on a local initialized to constant 1."
