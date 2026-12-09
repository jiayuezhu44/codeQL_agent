/**
 * @name Access to a local variable
 * @description Reports accesses that resolve to local variables.
 * @kind problem
 * @id java/metaop-193
 * @problem.severity recommendation
 */
import java

from VarAccess access, LocalVariableDecl variable
where access.getVariable() = variable
select access, "Access to local variable"
