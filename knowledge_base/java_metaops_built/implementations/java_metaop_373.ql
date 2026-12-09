/**
 * @name Get one transitive ancestor
 * @description Reports a source Java class that has a distinct source class ancestor reachable through at least two source-superclass edges.
 * @kind problem
 * @problem.severity warning
 * @id java/metaop-373
 */

import java

from Class c, Class a
where
  c.fromSource() and
  a.fromSource() and
  c != a and
  c.getASourceSupertype().getASourceSupertype+() = a
select c, "This class has $@ as a transitive ancestor.", a, a.getName()
