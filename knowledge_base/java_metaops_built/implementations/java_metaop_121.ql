/**
 * @name Final field
 * @description Check whether the field is final.
 * @kind problem
 * @id java_metaop_121
 * @problem.severity recommendation
 */
import java

from FieldDeclaration decl
where decl.getAField().hasModifier("final")
select decl, "This field is final."
