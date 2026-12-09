/**
 * @name Enums with annotation x
 * @description Reports enum declarations annotated with x.
 * @kind problem
 * @id java_metaop_323
 */
import java

from EnumType e, DeclAnnotation a, AnnotationType t
where a = e.getAnAnnotation() and t = a.getType() and t.getName() = "Mark"
select e, "Enum has annotation x."
