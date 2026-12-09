/**
 * @name Local variable declared final
 * @description Checks whether a local variable is explicitly declared final.
 * @kind problem
 * @id java_metaop_163
 */
import java

from LocalVariableDecl decl
where decl.hasModifier("final")
select decl, "Local variable is declared final."
