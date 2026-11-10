import python

from GlobalVariable gv
where gv.getId() = "value"
select gv, gv.getId(), "Variable name."
