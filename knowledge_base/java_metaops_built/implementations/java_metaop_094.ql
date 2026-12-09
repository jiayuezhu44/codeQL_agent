/**
 * @name Public constructor
 * @description Checks whether a constructor is public.
 * @kind problem
 * @problem.severity warning
 * @id java/public-constructor-metaop-094
 */
import java

from Constructor c
where c.isPublic()
select c, "Constructor is public."
