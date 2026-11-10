import python

from Attribute attr, Name base
where base = attr.getObject() and base.getId() = "cls"
select attr, base, "Attribute is accessed through cls."
