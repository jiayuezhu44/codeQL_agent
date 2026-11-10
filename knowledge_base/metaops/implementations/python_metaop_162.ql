import python

from Attribute attr
where attr.getCtx() instanceof Store or attr.getCtx() instanceof AugStore
select attr, "Attribute access is a write."
