/**
 * @name class_defines_specified_attribute
 * @description Checks whether a class body contains an assignment mentioning a specified attribute name.
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/class-defines-specified-attribute
 */

import python

from Class c, Assign assign, Attribute attr
where
  assign = c.getAStmt() and
  assign.contains(attr) and
  attr.getName() = "<TARGET_ATTRIBUTE>"
select c, attr, "Class defines or assigns the specified attribute name."
