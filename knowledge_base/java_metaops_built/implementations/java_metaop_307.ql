/**
 * @name Public record declaration
 * @description Checks whether a record is explicitly declared public.
 * @kind problem
 * @id java_metaop_307
 */
import java

from Record r, Modifier m
where m = r.getAModifier() and m.getName() = "public"
select r, "This record is public."
