import python

from Attribute attr, Expr receiver, Import imp
where
  receiver = attr.getObject() and
  receiver instanceof Name and
  imp.getScope() = attr.getScope() and
  imp.getAnImportedModuleName() = receiver.(Name).getId()
select attr, receiver
