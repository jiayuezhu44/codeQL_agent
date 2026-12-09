/**
 * @kind problem
 * @id java_metaop_009
 * @problem.severity warning
 */
import java

from Class target
where target.getName() = "Target" and target.isProtected()
select target, "This class is protected."
