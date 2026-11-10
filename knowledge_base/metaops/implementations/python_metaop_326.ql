/**
 * @name Check whether a type annotation is Any
 * @description Finds type annotation expressions whose exact text is Any.
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/python-metaop-326
 */

import python

from AnnAssign annotatedAssignment, Name ann
where
  ann = annotatedAssignment.getAnnotation() and
  // C1: Restrict the plain-name annotation to the exact Any identifier.
  ann.getId() = "Any"
select ann, "Type annotation is Any."
