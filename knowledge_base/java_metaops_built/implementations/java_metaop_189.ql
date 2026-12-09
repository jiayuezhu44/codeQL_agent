/**
 * @name Get variable declaration of accessed variable
 * @description Identifies field reads that resolve to a variable declared in the same compilation unit.
 * @kind problem
 * @id java_metaop_189
 */
import java

from FieldRead access, Variable variable
where
  variable = access.getVariable() and
  variable.getCompilationUnit() = access.getCompilationUnit()
select access, "Accesses variable " + variable.getName()

