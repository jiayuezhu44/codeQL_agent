import python

from Attribute attr, Class c, Assign assign, Name target, Name classRef
where
  classRef = attr.getObject() and
  classRef.getId() = c.getName() and
  assign = c.getAStmt() and
  target = assign.getTarget(0) and
  target.getId() = attr.getName()
select attr, target, "Attribute reference resolves to this class attribute definition."
