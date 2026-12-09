/**
 * @name Get the name of enum
 * @description Identifies enum type declarations.
 * @kind problem
 * @id java_metaop_313
 */
import java

from EnumType e
select e, "Enum declaration: " + e.getName()
