/**
 * @name Anonymous Runnable class
 * @description Identifies anonymous classes that implement Runnable.
 * @kind problem
 * @id java/anonymous-runnable-class
 * @problem.severity warning
 */
import java

from AnonymousClass c, RefType t
where c.extendsOrImplements(t) and t.getName() = "Runnable"
select c, "Anonymous class implements Runnable."
