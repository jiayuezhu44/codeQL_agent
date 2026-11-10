import python

from Attribute attr, Name base
where base = attr.getObject() and base.getId() = "self"
select attr, base, "Attribute is accessed through self."
