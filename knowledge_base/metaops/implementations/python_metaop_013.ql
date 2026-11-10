/**
 * @name from_import_member_alias
 * @description Gets aliases used by from-import members.
 * @kind problem
 * @problem.severity recommendation
 * @id py/metaop/manual/from-import-member-alias
 */

import python

from Alias a, ImportMember im, Expr imported, Expr aliasName
where
  imported = a.getValue() and
  imported = im and
  aliasName = a.getAsname() and
  aliasName.getLocation().getStartColumn() > a.getLocation().getStartColumn()
select im, aliasName, "From-import member has this alias."