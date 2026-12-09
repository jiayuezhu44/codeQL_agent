/**
 * @name Transitive parameter definition chain to return
 * @description Reports a return value that remains transitively dependent on a method parameter through a local variable definition chain.
 * @kind problem
 * @id java/metaop-460
 * @severity warning
 */

import java
import semmle.code.java.dataflow.SSA

predicate dependsOnParameter(SsaDefinition def, Parameter p) {
  (
    def instanceof SsaParameterInit and
    def.getSourceVariable().getVariable() = p
  )
  or
  exists(SsaExplicitWrite write, VarRead input, SsaDefinition inputDef |
    def = write and
    input = write.getDefiningExpr().getAChildExpr*() and
    inputDef.getARead() = input and
    dependsOnParameter(inputDef, p)
  )
  or
  exists(SsaPhiDefinition phi, SsaDefinition input |
    def = phi and
    phi.getAnInput() = input and
    dependsOnParameter(input, p)
  )
}

from ReturnStmt ret, Parameter p, VarRead read, SsaDefinition def
where
  ret.getEnclosingCallable() = p.getCallable() and
  read = ret.getExpr() and
  def.getARead() = read and
  dependsOnParameter(def, p)
select ret, "Return value remains transitively dependent on parameter $@.", p, p.getName()
