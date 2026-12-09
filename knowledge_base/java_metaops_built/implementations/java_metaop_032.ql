/**
 * @name Static member interface
 * @description Identifies interfaces that are static by virtue of being nested in another type.
 * @kind problem
 * @id java/metaop032
 * @problem.severity warning
 */

import java

from Interface i
where i instanceof MemberType
select i, "This interface is implicitly static because it is a member type."
