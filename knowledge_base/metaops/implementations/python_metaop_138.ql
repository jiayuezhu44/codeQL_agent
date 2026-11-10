import python

from Attribute attr, Name base
where base = attr.getObject() and
  base.getId() = "self"
select attr, "Attribute is an instance attribute access through self."
