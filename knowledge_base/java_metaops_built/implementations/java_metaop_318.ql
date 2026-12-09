/**
 * @name Enum constant declared by an enum
 * @description Reports each enum constant declared directly by an enum type.
 * @kind problem
 * @id java_metaop_318
 */
import java

from EnumConstant c, EnumType e
where c.getDeclaringType() = e
select c, "Enum constant declared by this enum."

