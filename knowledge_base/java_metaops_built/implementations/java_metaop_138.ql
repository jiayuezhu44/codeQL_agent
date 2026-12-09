/**
 * @name Field has record type
 * @description Checks whether a field is declared with a record type.
 * @kind problem
 * @id java_metaop_138
 */
import java

from FieldDeclaration field, Record record
where field.getTypeAccess().getType() = record
select field, "Field is declared with record type " + record.getName()
