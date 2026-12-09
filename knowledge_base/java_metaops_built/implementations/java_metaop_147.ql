/**
 * @name Local variable named target
 * @description Reports local variable declarations whose name is exactly target.
 * @kind problem
 * @id java_metaop_147
 */

import java

from LocalVariableDeclExpr decl
where decl.getName() = "target"
select decl, decl.getName()
