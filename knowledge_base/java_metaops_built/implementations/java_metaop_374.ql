/**
 * @name Get one transitive descendant
 * @description Identifies a source class that is a transitive descendant of another source class.
 * @kind problem
 * @problem.severity warning
 * @id java/metaop-374
 */

import java

from Class descendant, Class ancestor
where
  descendant.fromSource() and
  ancestor.fromSource() and
  descendant != ancestor and
  descendant.getASupertype().getASupertype+() = ancestor
select descendant, "This class is a transitive descendant of " + ancestor.getName() + "."
