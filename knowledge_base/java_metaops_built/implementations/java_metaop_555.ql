/**
 * @name Get one resource of try-with-resources
 * @description Identifies resource declarations in a try-with-resources statement.
 * @kind problem
 * @problem.severity warning
 * @id java/metaop-555
 */
import java

from TryStmt t, LocalVariableDeclStmt d
where d = t.getResourceDecl(_)
select d, "Resource declaration in try-with-resources."
