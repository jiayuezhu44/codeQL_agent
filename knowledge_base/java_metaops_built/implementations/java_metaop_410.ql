/** @name Get exceptional CFG successor
 * @description Reports a throw statement and its in-method catch handler.
 * @kind problem
 * @id java_metaop_410
 */
import java

from ThrowStmt t, CatchClause c
where c = t.getLexicalCatchIfAny()
select t, "Exceptional successor catch: " + c.toString()
